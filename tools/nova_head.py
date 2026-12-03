"""Editable Nova head, short bob, cat ears, and facial shape keys.

Coordinates: metres, Z up, front = -Y. This module does not clear the scene.
Public entry point: create_head(materials) -> list[bpy.types.Object].
Each returned object has a ``bone`` property for the owning deformation bone.
NovaFace contains continuous skin plus deliberately separate eye/lip surfaces;
the expression keys deform those surfaces together, with no baked facial image.
"""
import bpy
import math
from mathutils import Vector

PI = math.pi
TAU = 2 * PI


def _interp(profile, z, column):
    if z <= profile[0][0]:
        return profile[0][column]
    if z >= profile[-1][0]:
        return profile[-1][column]
    for i in range(len(profile) - 1):
        a, b = profile[i], profile[i + 1]
        if a[0] <= z <= b[0]:
            t = (z - a[0]) / (b[0] - a[0])
            # Cubic Hermite interpolation with height-aware tangent estimates.
            am = profile[max(0, i - 1)]
            bp = profile[min(len(profile) - 1, i + 2)]
            ma = (b[column] - am[column]) / max(1e-9, b[0] - am[0])
            mb = (bp[column] - a[column]) / max(1e-9, bp[0] - a[0])
            h = b[0] - a[0]
            return ((2*t**3 - 3*t**2 + 1)*a[column]
                    + (t**3 - 2*t*t + t)*h*ma
                    + (-2*t**3 + 3*t*t)*b[column]
                    + (t**3 - t*t)*h*mb)


HEAD_PROFILE = [
    (1.389, .005, .010, -.006),
    (1.400, .027, .033, -.004),
    (1.420, .055, .055, .000),
    (1.445, .079, .078, .003),
    (1.470, .100, .094, .005),
    (1.500, .117, .104, .004),
    (1.535, .126, .110, .003),
    (1.575, .127, .112, .004),
    (1.615, .115, .106, .005),
    (1.650, .087, .084, .005),
    (1.675, .036, .036, .004),
    (1.682, .003, .003, .004),
]


def _front_y(x, z):
    rx = max(.005, _interp(HEAD_PROFILE, z, 1))
    ry = max(.005, _interp(HEAD_PROFILE, z, 2))
    cy = _interp(HEAD_PROFILE, z, 3)
    c = math.sqrt(max(0, 1 - min(1, abs(x / rx))**2))
    y = cy - ry * c**.58
    # Sculpted nose, cheek, lip and eye-socket transitions are part of the skin.
    y -= .0115 * math.exp(-(x/.012)**2 - ((z-1.479)/.016)**2)
    y -= .0030 * math.exp(-(x/.023)**2 - ((z-1.449)/.013)**2)
    y -= .0024 * math.exp(-((abs(x)-.077)/.024)**2 - ((z-1.482)/.021)**2)
    y += .0015 * math.exp(-((abs(x)-.055)/.035)**2 - ((z-1.516)/.023)**2)
    return y


class _Mesh:
    def __init__(self, name, mats):
        self.name = name
        self.mats = mats
        self.verts = []
        self.faces = []
        self.face_mats = []
        self.uvs = []
        self.tags = []

    def v(self, co, uv=(0, 0), tag=None):
        self.verts.append(tuple(co))
        self.uvs.append(tuple(uv))
        self.tags.append(tag or ('skin',))
        return len(self.verts) - 1

    def f(self, inds, mat):
        self.faces.append(tuple(inds))
        self.face_mats.append(mat)

    def object(self, bone='Head'):
        mesh = bpy.data.meshes.new(self.name + '_Mesh')
        mesh.from_pydata(self.verts, [], self.faces)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        bpy.context.collection.objects.link(obj)
        keys = list(dict.fromkeys(self.face_mats))
        for k in keys:
            mesh.materials.append(self.mats[k])
        ids = {k: i for i, k in enumerate(keys)}
        for p, k in zip(mesh.polygons, self.face_mats):
            p.material_index = ids[k]
            p.use_smooth = True
        uv = mesh.uv_layers.new(name='UVMap')
        for poly in mesh.polygons:
            pu=[self.uvs[mesh.loops[li].vertex_index][0] for li in poly.loop_indices]
            wraps=max(pu)-min(pu)>.5
            for li in poly.loop_indices:
                u,v=self.uvs[mesh.loops[li].vertex_index]
                uv.data[li].uv = (u+1 if wraps and u<.5 else u,v)
        obj['bone'] = bone
        obj['nova_part'] = self.name
        return obj


def _tube(mesh, points, radius, mat, sides=6, tag=('detail',), squash=1):
    points = [Vector(p) for p in points]
    rows = []
    for i, p in enumerate(points):
        tangent = (points[min(i+1, len(points)-1)] - points[max(0, i-1)]).normalized()
        ref = Vector((0, -1, 0))
        if abs(tangent.dot(ref)) > .95:
            ref = Vector((0, 0, 1))
        a = tangent.cross(ref).normalized()
        b = tangent.cross(a).normalized()
        r = radius[i] if isinstance(radius, (list, tuple)) else radius
        row = []
        for j in range(sides):
            q = p + a * (math.cos(TAU*j/sides)*r) + b * (math.sin(TAU*j/sides)*r*squash)
            row.append(mesh.v(q, (j/sides, i/max(1, len(points)-1)), tag))
        rows.append(row)
    for i in range(len(rows)-1):
        for j in range(sides):
            mesh.f((rows[i][j], rows[i][(j+1)%sides], rows[i+1][(j+1)%sides], rows[i+1][j]), mat)
    mesh.f(tuple(reversed(rows[0])), mat)
    mesh.f(tuple(rows[-1]), mat)


def _ellipse(mesh, cx, cz, rx, rz, mat, yfun, tag, segments=40, rings=5, slant=0):
    center = mesh.v((cx, yfun(cx, cz), cz), (.5, .5), tag)
    rows = []
    for ring in range(1, rings+1):
        f = ring / rings
        row=[]
        for j in range(segments):
            a = TAU*j/segments
            x = cx + rx * f * math.cos(a)
            z = cz + rz * f * math.sin(a) + slant*(x-cx)/max(rx, .0001)
            row.append(mesh.v((x, yfun(x,z), z), (.5+.5*f*math.cos(a), .5+.5*f*math.sin(a)), tag))
        rows.append(row)
    for j in range(segments):
        mesh.f((center, rows[0][j], rows[0][(j+1)%segments]), mat)
    for i in range(len(rows)-1):
        for j in range(segments):
            mesh.f((rows[i][j], rows[i+1][j], rows[i+1][(j+1)%segments], rows[i][(j+1)%segments]), mat)


def _face(mats):
    m = _Mesh('NovaFace', mats)
    rings, sides = 48, 64
    rows=[]
    for i in range(rings+1):
        z = 1.389 + (1.682-1.389)*i/rings
        rx = max(.001, _interp(HEAD_PROFILE, z, 1))
        ry = max(.001, _interp(HEAD_PROFILE, z, 2))
        cy = _interp(HEAD_PROFILE, z, 3)
        row=[]
        for j in range(sides):
            a=TAU*j/sides
            x=rx*math.sin(a)
            c=math.cos(a)
            if c >= 0:
                y=_front_y(x,z)
            else:
                y=cy-ry*c
            row.append(m.v((x,y,z), (j/sides, i/rings), ('skin',)))
        rows.append(row)
    for i in range(rings):
        for j in range(sides):
            m.f((rows[i][j], rows[i][(j+1)%sides], rows[i+1][(j+1)%sides], rows[i+1][j]), 'skin')
    m.f(tuple(reversed(rows[0])), 'skin')
    m.f(tuple(rows[-1]), 'skin')

    # Sculptural eye surfaces: open almond contour, colored iris, upper/lower lash.
    eye_params={}
    for side in [-1,1]:
        cx,cz=side*.055,1.516
        eye_params[side]=(cx,cz)
        rx,upper,lower=.037,.020,.014
        def eye_y(x,z, side=side, cx=cx, cz=cz):
            u=(x-cx)/rx
            v=(z-cz)/.020
            return _front_y(x,z)-.0017-.0065*max(0,1-u*u-v*v)
        segs=48
        erows=[]
        center=m.v((cx,eye_y(cx,cz),cz),(.5,.5),('eye',side,'white'))
        for r in range(1,7):
            f=r/6
            row=[]
            for j in range(segs):
                a=TAU*j/segs
                u=math.cos(a)
                v=math.sin(a)
                x=cx+rx*f*u
                # A flatter pointed almond gives the anime eyelid silhouette.
                z=cz+(upper if v>0 else lower)*f*v*(.80+.20*abs(v))+side*.0028*f*u
                row.append(m.v((x,eye_y(x,z),z),(.5+.5*f*u,.5+.5*f*v),('eye',side,'white')))
            erows.append(row)
        for j in range(segs):
            m.f((center,erows[0][j],erows[0][(j+1)%segs]),'white')
        for r in range(len(erows)-1):
            for j in range(segs):
                m.f((erows[r][j],erows[r+1][j],erows[r+1][(j+1)%segs],erows[r][(j+1)%segs]),'white')
        # Iris layers sit on the same bulging eye surface, avoiding globe eyes.
        iy=lambda x,z: eye_y(x,z)-.00055
        iris_x=cx-side*.0065
        _ellipse(m,iris_x,cz-.0005,.0151,.0178,'hair_dark',iy,('eye',side,'iris'),40,4)
        # Triangular radial iris sectors retain editable jewel-like striations.
        center_i=m.v((iris_x,iy(iris_x,cz)-.0003,cz),(.5,.5),('eye',side,'iris'))
        iris_rows=[]
        for ring in range(1,7):
            rr=ring/6
            row=[]
            for j in range(40):
                a=TAU*j/40
                x=iris_x+.0136*rr*math.cos(a)
                z=cz-.0005+.0163*rr*math.sin(a)
                row.append(m.v((x,iy(x,z)-.0003,z),(.5+.5*rr*math.cos(a),.5+.5*rr*math.sin(a)),('eye',side,'iris')))
            iris_rows.append(row)
        for j in range(40):
            m.f((center_i,iris_rows[0][j],iris_rows[0][(j+1)%40]),'iris')
        for r in range(5):
            for j in range(40):
                shade='iris_light' if math.sin(TAU*(j+.5)/40)<-.15 and (r+j)%3 else 'iris'
                if math.sin(TAU*(j+.5)/40)>.45:
                    shade='hair'
                m.f((iris_rows[r][j],iris_rows[r+1][j],iris_rows[r+1][(j+1)%40],iris_rows[r][(j+1)%40]),shade)
        _ellipse(m,iris_x,cz+.0005,.0052,.0115,'ink',lambda x,z:iy(x,z)-.0007,('eye',side,'pupil'),32,3)
        _ellipse(m,iris_x-.0055,cz+.008,.0044,.0054,'cream',lambda x,z:iy(x,z)-.0011,('eye',side,'glint'),24,2)
        _ellipse(m,iris_x+.005,cz-.006,.0019,.0025,'white',lambda x,z:iy(x,z)-.0012,('eye',side,'glint'),20,2)
        # Upper lash is a tapered ribbon; three outer wing tips, never rods.
        top=[]
        bottom=[]
        for j in range(25):
            u=-1+2*j/24
            v=max(0,1-u*u)**.5
            x=cx+rx*u
            z=cz+upper*v*(.80+.20*v)+side*.0028*u
            top.append((x,eye_y(x,z)-.0006,z))
        _tube(m,top,[.00065+.00135*math.sin(PI*j/24)**.6 for j in range(25)],'ink',6,('lash',side,'upper'),.5)
        for j in range(23):
            u=-1+2*j/22
            v=max(0,1-u*u)**.5
            x=cx+rx*u
            z=cz-lower*v*(.80+.20*v)+side*.0028*u
            bottom.append((x,eye_y(x,z)-.0005,z))
        _tube(m,bottom,[.00035+.00035*math.sin(PI*j/22) for j in range(23)],'rose',5,('lash',side,'lower'),.7)
        closed=[]
        for j in range(25):
            u=-1+2*j/24
            x=cx+rx*u
            z=cz-.003+side*.003*u+.0025*u*u
            closed.append((x,_front_y(x,z)+.004,z))
        _tube(m,closed,[.00035+.00110*math.sin(PI*j/24)**.55 for j in range(25)],'ink',6,('closed_lash',side),.6)
        out=cx+side*rx
        for k in range(3):
            x=out-side*(.002+k*.004)
            z=cz+.003+(.004+k*.003)
            p0=(x,eye_y(x,z)-.001,z)
            p1=(x+side*(.008-k*.001),eye_y(x,z)-.001,z+.005+k*.0005)
            _tube(m,[p0,p1],[.0016,.0001],'ink',5,('lash',side,'upper'),.6)
        # Eyebrow, blush hatching and tiny lower-lid highlight.
        brow=[]
        for j in range(15):
            u=-1+2*j/14
            x=cx+.030*u
            z=1.554+.004*(1-u*u)+side*.002*u
            brow.append((x,_front_y(x,z)-.0015,z))
        _tube(m,brow,[.0007+.001*math.sin(PI*j/14) for j in range(15)],'hair',6,('brow',side),.5)
        # Blush is a smooth slim skin-colored patch plus three restrained marks.
        _ellipse(m,side*.079,1.480,.020,.006,'blush',lambda x,z:_front_y(x,z)-.00035,('cheek',side),36,3)
        for k in range(3):
            x=side*(.069+k*.007)
            pts=[]
            for j in range(4):
                xx=x+side*(j/3-.5)*.002
                z=1.480+(j/3-.5)*.004
                pts.append((xx,_front_y(xx,z)-.0009,z))
            _tube(m,pts,.00042,'rose',4,('cheek',side),.6)

    # Small nose tint and curved mouth; all mouth components share normalized
    # coordinates so every viseme can resize the aperture and lips coherently.
    nose=[]
    for j in range(9):
        x=-.0035+.007*j/8
        z=1.4725-.001*(1-(x/.0035)**2)
        nose.append((x,_front_y(x,z)-.00045,z))
    _tube(m,nose,.0004,'blush',5,('nose',),.6)

    mouth_cz=1.446
    hx,hz=.018,.0028
    def mouth_co(u,v,offset):
        x=hx*u
        z=mouth_cz+hz*v+.0027*u*u
        return (x,_front_y(x,z)-offset,z)
    # Mouth dark inner patch.
    center=m.v(mouth_co(0,0,.0018),(.5,.5),('mouth','inner',0,0,.0018))
    mr=[]
    for r in range(1,5):
        row=[]
        f=r/4
        for j in range(40):
            a=TAU*j/40
            u,v=f*math.cos(a),f*math.sin(a)
            row.append(m.v(mouth_co(u,v,.0018),(.5+.5*u,.5+.5*v),('mouth','inner',u,v,.0018)))
        mr.append(row)
    for j in range(40):
        m.f((center,mr[0][j],mr[0][(j+1)%40]),'ink')
    for r in range(3):
        for j in range(40):
            m.f((mr[r][j],mr[r+1][j],mr[r+1][(j+1)%40],mr[r][(j+1)%40]),'ink')
    # Delicate colored lip contours, with proper small ribbon thickness.
    for upper in [True,False]:
        row=[]
        for j in range(33):
            u=-1+2*j/32
            v=math.sqrt(max(0,1-u*u))*(1 if upper else -1)
            if j in (0,32):
                # One shared corner avoids a zero-area triangle when the ribbon
                # tapers to zero width. All visemes use the same u/v there.
                ci=m.v(mouth_co(u,v,.0022),((u+1)/2,.5),('mouth','lip',u,v,.0022))
                row.extend([ci,ci])
                continue
            for edge in [-1,1]:
                vv=v+edge*.10*math.sin(PI*j/32)
                row.append(m.v(mouth_co(u,vv,.0022),((u+1)/2,(edge+1)/2),('mouth','lip',u,vv,.0022)))
        for j in range(32):
            ids=(row[2*j],row[2*j+3],row[2*j+2]) if j==0 else ((row[2*j],row[2*j+1],row[2*j+2]) if j==31 else (row[2*j],row[2*j+1],row[2*j+3],row[2*j+2]))
            m.f(ids,'rose' if not upper else 'blush')
    # Teeth strip and tongue lie inside the aperture. Neutral pose is a tiny smile.
    for label,mat,v0,v1,halfwidth in [('teeth','cream',.35,.68,.76),('tongue','rose',-.70,-.35,.64)]:
        tr=[]
        for j in range(17):
            u=(-1+2*j/16)*halfwidth
            for v in [v0,v1]:
                tr.append(m.v(mouth_co(u,v,.00205),((u+1)/2,(v+1)/2),('mouth',label,u,v,.00205)))
        for j in range(16):
            m.f((tr[2*j],tr[2*j+1],tr[2*j+3],tr[2*j+2]),mat)

    obj=m.object()
    obj['expression_mesh']=True
    obj['expression_notes']='Editable skin and eye/lip shells; BlinkLeft/BlinkRight and 15 standard VRChat visemes.'
    obj.shape_key_add(name='Basis',from_mix=False)
    # Blink collapses eye surfaces into the lid line, and lowers the upper lash.
    for side,keyname in [(1,'BlinkLeft'),(-1,'BlinkRight')]:
        key=obj.shape_key_add(name=keyname,from_mix=False)
        cx,cz=eye_params[side]
        for i,(co,tag) in enumerate(zip(m.verts,m.tags)):
            if len(tag)<2 or tag[1]!=side:
                continue
            if tag[0] not in ['eye','lash','closed_lash']:
                continue
            x,y,z=co
            if tag[0]=='closed_lash':
                key.data[i].co=(x,_front_y(x,z)-.0035,z)
                continue
            u=(x-cx)/.037
            closed=cz-.003+.003*side*u+.0025*(u*u)
            if tag[0]=='eye':
                zz=closed+(z-cz)*.008
                yy=_front_y(x,zz)+.0010
            else:
                zz=closed+(z-cz)*.035
                yy=_front_y(x,zz)-.0040
            key.data[i].co=(x,yy,zz)
    both=obj.shape_key_add(name='Blink',from_mix=False)
    basis=obj.data.shape_keys.key_blocks['Basis']
    lkey=obj.data.shape_keys.key_blocks['BlinkLeft']
    rkey=obj.data.shape_keys.key_blocks['BlinkRight']
    for i in range(len(both.data)):
        both.data[i].co=lkey.data[i].co+rkey.data[i].co-basis.data[i].co
    shape_defs={
        'vrc.v_sil':(.018,.0028,0), 'vrc.v_pp':(.016,.0007,0),
        'vrc.v_ff':(.018,.004,0), 'vrc.v_th':(.020,.0055,-.001),
        'vrc.v_dd':(.017,.007,-.0015), 'vrc.v_kk':(.019,.010,-.003),
        'vrc.v_ch':(.012,.009,-.002), 'vrc.v_ss':(.022,.0038,0),
        'vrc.v_nn':(.016,.006,-.001), 'vrc.v_rr':(.013,.009,-.002),
        'vrc.v_aa':(.018,.016,-.005), 'vrc.v_e':(.024,.009,-.002),
        'vrc.v_ih':(.018,.008,-.002), 'vrc.v_oh':(.0125,.015,-.004),
        'vrc.v_ou':(.009,.010,-.003),
    }
    for name,(ax,az,dz) in shape_defs.items():
        key=obj.shape_key_add(name=name,from_mix=False)
        if name=='vrc.v_sil':
            continue
        for i,(co,tag) in enumerate(zip(m.verts,m.tags)):
            x,y,z=co
            if tag[0]=='mouth':
                _,label,u,v,offset=tag
                xx=ax*u
                zz=mouth_cz+dz+az*v+.0027*u*u
                yy=_front_y(xx,zz)-offset
                key.data[i].co=(xx,yy,zz)
            # Lip apertures follow the undeformed facial surface. The optional
            # jaw rig can provide larger jaw motion without moving the mouth
            # shell into the head when a viseme is applied on its own.
    smile=obj.shape_key_add(name='Smile',from_mix=False)
    for i,(co,tag) in enumerate(zip(m.verts,m.tags)):
        x,y,z=co
        if tag[0]=='mouth':
            _,label,u,v,offset=tag
            xx=.021*u
            zz=mouth_cz+.003+ .0040*v + .0045*u*u
            smile.data[i].co=(xx,_front_y(xx,zz)-offset,zz)
        elif tag[0]=='cheek':
            smile.data[i].co.z+=.0015
    # Eye color surfaces can follow their named eye bones. Root must preserve
    # these groups when adding the armature (the rest uses Head).
    head=obj.vertex_groups.new(name='Head')
    left=obj.vertex_groups.new(name='LeftEye')
    right=obj.vertex_groups.new(name='RightEye')
    for i,tag in enumerate(m.tags):
        if tag[0]=='eye' and tag[2] in ['iris','pupil','glint']:
            (left if tag[1]==1 else right).add([i],1,'REPLACE')
        else:
            head.add([i],1,'REPLACE')
    obj['eye_bone_centers']=[.055,-.099,1.516,-.055,-.099,1.516]
    return obj


HAIR_PROFILE=[(1.375,.112,.102),(1.400,.130,.118),(1.440,.141,.127),
              (1.490,.145,.132),(1.550,.146,.130),(1.600,.137,.118),
              (1.640,.112,.098),(1.670,.071,.064),(1.692,.001,.001)]


def _hair_surface(theta,z,extra=0):
    rx=max(.001,_interp(HAIR_PROFILE,z,1))+extra
    ry=max(.001,_interp(HAIR_PROFILE,z,2))+extra
    return Vector((rx*math.sin(theta),-.0-ry*math.cos(theta),z))


def _bezier(points,t):
    p=[Vector(q) for q in points]
    if len(p)==4:
        return (1-t)**3*p[0]+3*(1-t)**2*t*p[1]+3*(1-t)*t*t*p[2]+t**3*p[3]
    f=t*(len(p)-1)
    i=min(len(p)-2,int(f))
    return p[i].lerp(p[i+1],f-i)


def _lock(name,points,width,mats,highlight=True,side_normal=None):
    m=_Mesh(name,mats)
    rows=[]
    lengthsteps=19
    around=10
    for i in range(lengthsteps+1):
        t=i/lengthsteps
        center=_bezier(points,t)
        tangent=(_bezier(points,min(1,t+.01))-_bezier(points,max(0,t-.01))).normalized()
        normal=Vector(side_normal) if side_normal else Vector((center.x,center.y,0))
        if normal.length<.01:
            normal=Vector((0,-1,0))
        normal.normalize()
        across=tangent.cross(normal).normalized()
        normal=across.cross(tangent).normalized()
        # broad continuous strand ending in a sharp but clean tip
        w=width*(.52+.55*math.sin(PI*t)**.55)*(1-t**8)+.00025
        thickness=.0032*(.55+.45*math.sin(PI*t))*(1-t**6)+.0001
        row=[]
        for j in range(around):
            a=TAU*j/around
            co=center+across*(math.cos(a)*w/2)+normal*(math.sin(a)*thickness)
            row.append(m.v(co,(j/around,t),('hair',)))
        rows.append(row)
    for i in range(lengthsteps):
        for j in range(around):
            mat='hair_dark' if j>=5 else 'hair'
            m.f((rows[i][j],rows[i+1][j],rows[i+1][(j+1)%around],rows[i][(j+1)%around]),mat)
    m.f(tuple(reversed(rows[0])),'hair')
    m.f(tuple(rows[-1]),'hair')
    if highlight:
        hs=[]
        for i in range(15):
            t=.14+.67*i/14
            center=_bezier(points,t)
            tangent=(_bezier(points,t+.005)-_bezier(points,t-.005)).normalized()
            normal=Vector(side_normal) if side_normal else Vector((center.x,center.y,0))
            if normal.length<.01: normal=Vector((0,-1,0))
            normal.normalize()
            across=tangent.cross(normal).normalized()
            normal=across.cross(tangent).normalized()
            thick=.0032*(.55+.45*math.sin(PI*t))*(1-t**6)+.0004
            sw=width*.045*math.sin(PI*i/14)**.6+.0001
            for sign in [-1,1]:
                hs.append(m.v(center+normal*thick+across*(sign*sw),(i/14,(sign+1)/2),('hair',)))
        for i in range(14):
            m.f((hs[2*i],hs[2*i+2],hs[2*i+3],hs[2*i+1]),'hair_light')
    return m.object()


def _hair(mats):
    out=[]
    m=_Mesh('NovaHair_Cap',mats)
    rows=[]
    nr,ns=21,64
    for i in range(nr+1):
        t=i/nr
        row=[]
        for j in range(ns):
            theta=TAU*j/ns
            front=max(0,math.cos(theta))
            bottom=1.390+.178*front**3
            z=1.691-(1.691-bottom)*t
            # Leave real scalp clearance at the rear crown, including theta=pi
            # where the strand ripple alone would be exactly zero.
            extra=.0035+.0018*math.sin(theta*14)**2*t
            p=_hair_surface(theta,z,extra)
            row.append(m.v(p,(j/ns,t),('hair',)))
        rows.append(row)
    for i in range(nr):
        for j in range(ns):
            m.f((rows[i][j],rows[i][(j+1)%ns],rows[i+1][(j+1)%ns],rows[i+1][j]),'hair')
    # The bob is an open shell. Closing this non-planar boundary with an ngon
    # would put a diagonal sheet across the face.
    out.append(m.object())
    # Broad, overlapping side/back locks create a rounded bob with tapered tips.
    for k,deg in enumerate([56,77,99,122,146,170,194,218,242,264,285,305]):
        a=math.radians(deg)
        a0=a*.90 if a<PI else TAU-(TAU-a)*.90
        p0=_hair_surface(a0,1.660,.002)
        p1=_hair_surface(a,1.585,.005)
        p2=_hair_surface(a,1.447,.007)
        p3=_hair_surface(a+(.04 if k%2 else -.04),1.389+(k%3)*.005,.003)
        out.append(_lock('NovaHair_Bob_%02d'%k,[p0,p1,p2,p3],.036,mats,k%3!=1))
    # Front bangs, spaced to leave both almond eyes visible.
    bangs=[
        [(-.012,-.038,1.684),(-.025,-.113,1.656),(-.019,-.132,1.575),(.011,-.123,1.538)],
        [(.016,-.035,1.683),(.036,-.109,1.651),(.027,-.134,1.589),(.029,-.125,1.552)],
        [(-.044,-.024,1.674),(-.071,-.104,1.632),(-.062,-.126,1.584),(-.041,-.124,1.554)],
        [(.047,-.021,1.674),(.075,-.103,1.630),(.066,-.126,1.586),(.052,-.121,1.558)],
        [(-.079,-.014,1.658),(-.112,-.082,1.608),(-.111,-.102,1.554),(-.095,-.107,1.520)],
        [(.081,-.010,1.657),(.115,-.080,1.607),(.116,-.100,1.550),(.098,-.107,1.516)],
    ]
    for i,p in enumerate(bangs):
        out.append(_lock('NovaHair_Bang_%02d'%i,p,.040 if i<4 else .033,mats,True,(0,-1,0)))
    for side in [-1,1]:
        points=[(side*.113,-.053,1.590),(side*.135,-.077,1.527),
                (side*.131,-.080,1.431),(side*.109,-.077,1.390)]
        out.append(_lock('NovaHair_FaceFrame_'+('L' if side>0 else 'R'),points,.035,mats,True,(side*.3,-1,0)))
    return out


def _ear(mats,side):
    name='NovaEar_'+('L' if side>0 else 'R')
    m=_Mesh(name,mats)
    # Rounded triangular pinna with a substantial rim and distinct front inset.
    verts2=[(.038,1.636),(.165,1.646),(.174,1.791)]
    verts2=[(side*x,z) for x,z in verts2]
    center=Vector((side*.123,-.009,1.699))
    outer=[]
    for i in range(len(verts2)):
        a=Vector(verts2[i]); b=Vector(verts2[(i+1)%len(verts2)])
        for j in range(7):
            t=j/7
            p=a.lerp(b,t)
            # Slightly convex silhouette keeps the ear soft while preserving tips.
            n=Vector((-(b-a).y,(b-a).x)).normalized()
            p += n*.003*math.sin(PI*t)
            outer.append(p)
    count=len(outer)
    rings=[]
    for r in range(5):
        f=r/4
        if r==0:
            ci=m.v((center.x,-.022,center.z),(.5,.5),('ear',))
            rings.append([ci]*count)
            continue
        row=[]
        for j,p in enumerate(outer):
            x=center.x+(p.x-center.x)*f
            z=center.z+(p.y-center.z)*f
            y=-.012-.010*(1-f*f)
            row.append(m.v((x,y,z),(j/count,f),('ear',)))
        rings.append(row)
    for r in range(4):
        for j in range(count):
            inds=(rings[r][j],rings[r+1][j],rings[r+1][(j+1)%count]) if r==0 else (rings[r][j],rings[r+1][j],rings[r+1][(j+1)%count],rings[r][(j+1)%count])
            m.f(inds,'hair')
    back=[]
    for p in outer:
        back.append(m.v((p.x,.011,p.y),(0,0),('ear',)))
    c=m.v((center.x,.027,center.z),(.5,.5),('ear',))
    for j in range(count):
        m.f((c,back[(j+1)%count],back[j]),'hair')
        m.f((rings[-1][j],back[j],back[(j+1)%count],rings[-1][(j+1)%count]),'hair_dark')
    # Pink inner ear inset.
    ins=[]
    for r in range(5):
        f=.74*r/4
        if r==0:
            ci=m.v((center.x,-.0227,center.z),(.5,.5),('ear',))
            ins.append([ci]*count)
            continue
        row=[]
        for j,p in enumerate(outer):
            x=center.x+(p.x-center.x)*f
            z=center.z+(p.y-center.z)*f
            y=-.012-.010*(1-f*f)-.0007
            row.append(m.v((x,y,z),(j/count,f),('ear',)))
        ins.append(row)
    for r in range(4):
        for j in range(count):
            inds=(ins[r][j],ins[r+1][j],ins[r+1][(j+1)%count]) if r==0 else (ins[r][j],ins[r+1][j],ins[r+1][(j+1)%count],ins[r][(j+1)%count])
            m.f(inds,'pink' if r<3 else 'rose')
    # Five overlapping tapered cream tufts form fur at the inner base.
    for k in range(5):
        x=side*(.074+.015*k)
        z=1.666+(.012 if k in [1,3] else 0)
        p=[(x-side*.012,-.025,z-.010),(x-side*.005,-.034,z+.018),
           (x+side*.004,-.033,z+.020+(k%2)*.005),(x+side*.014,-.025,z-.003)]
        ids=[m.v(q,(j/3,0),('ear',)) for j,q in enumerate(p)]
        mid=m.v((x,-.040,z+.004),(.5,.5),('ear',))
        for j in range(4):
            m.f((ids[j],ids[(j+1)%4],mid),'cream')
    if side<0:
        m.faces=[tuple(reversed(f)) for f in m.faces]
    return m.object('EarLeft' if side>0 else 'EarRight')


def _clips(mats):
    out=[]
    # Pink X clip on camera-left; compact white cat clip on camera-right.
    for k,angle in enumerate([-.52,.52]):
        m=_Mesh('NovaHairClip_Cross_%d'%k,mats)
        center=Vector((-.089,-.113,1.587))
        direction=Vector((math.cos(angle),0,math.sin(angle)))
        _tube(m,[center-direction*.015,center+direction*.015],.0027,'pink',8,('clip',),.58)
        out.append(m.object())
    m=_Mesh('NovaHairClip_Cat',mats)
    cx,cz=.093,1.608
    yf=lambda x,z:-.112-.0015*(1-((x-cx)/.015)**2)
    _ellipse(m,cx,cz,.0125,.009,'cream',yf,('clip',),32,4)
    for side in [-1,1]:
        p=[(cx+side*.0045,-.113,cz+.006),(cx+side*.0095,-.113,cz+.015),
           (cx+side*.013,-.113,cz+.004)]
        ids=[m.v(q,(0,0),('clip',)) for q in p]
        m.f(ids,'cream')
        _ellipse(m,cx+side*.0048,cz+.001,.00115,.00165,'ink',lambda x,z:-.115,('clip',),16,2)
        _ellipse(m,cx+side*.008,cz-.003,.0025,.0012,'pink',lambda x,z:-.115,('clip',),16,2)
    _tube(m,[(cx-.002,-.115,cz-.002),(cx,-.115,cz-.003),(cx+.002,-.115,cz-.002)],.0005,'rose',5,('clip',),.7)
    out.append(m.object())
    return out


def create_head(materials):
    """Build and return Nova's editable facial, hair, ear and clip meshes.

    ``materials`` maps skin, blush, hair, hair_light, hair_dark, pink, rose,
    cream, white, ink, iris, iris_light and gold to bpy material datablocks.
    Preserve NovaFace's Head/LeftEye/RightEye vertex groups when rigging.
    """
    result=[_face(materials)]
    result.extend(_hair(materials))
    result.extend([_ear(materials,-1),_ear(materials,1)])
    result.extend(_clips(materials))
    return result
