# Nova — model direction

## Requested result

A real editable Blender model and a Unity scene for a VRChat avatar. The character is Nova, the creative mascot/persona described in the supplied handoff. The current outfit reference is the visual source; the requested change is short hair.

## Preserved visual features

The character has a rounded, layered plum bob ending at the jaw/nape; pink-violet anime eyes; pale warm skin; crossed pink and white cat hair clips; upright cat ears with pink interiors and pale tufts; and a curved plum tail with a pink bow.

The outfit follows the reference's blush-pink hoodie dress, roomy X-laced sleeves, cream neckline/cuffs/hem, cat-face pocket, two pom-pom draw cords, lowered cat hood with ear corners, large back bow, white thigh-highs with small pink bows and matching pink high-top sneakers. The sneaker paw patches have four toe beans and one central pad. The reference's small heart choker is retained.

The default hairstyle for this revision is short. Long rear locks and ponytails are absent. Sneakers follow the selected reference; this variant does not use the separate heel designs mentioned in the broader persona handoff.

## Mesh and setup decisions

The Blender source keeps semantic parts separated for editing, with colored materials and UV layouts. The exported PC model combines those parts into one skinned renderer and one palette texture to reduce material draw calls. Facial shapes survive the merge. The export uses a T-pose; the Blender studio uses a relaxed arm pose for review.

The skeleton includes humanoid limbs, fingers, eyes, ears and tail. The hoodie hem follows the thighs partially during leg motion, while the upper garment follows the torso. These weights have been authored and checked for normalization; native VRChat crouch/sit and full-body tracking still need a motion review.

The Unity setup uses native VRChat components and an Editor-only builder. Its only expression-menu control is Smile. Automatic blinking owns the combined Blink shape, avoiding a held-wink layer that would add a second closure on the same vertices.

## Revision status

This is a first handmade 3D interpretation. It is not an exact sculpture of every illustrated fold, nor a completed in-client fitting. The remaining art review is easiest with the included front/back/side renders and editable source: refine hair-lock variation and ear fur, then inspect clothing at the user's preferred proportions and motion ranges.

The original conversation handoff contains wider project history; it is not part of the public project files. The compact character direction here is sufficient for this avatar revision.
