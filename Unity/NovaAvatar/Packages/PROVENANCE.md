# Official VRChat package provenance

The VPM manifests pin `com.vrchat.base` and `com.vrchat.avatars` to **3.10.6**. Their contents are intentionally excluded from source control. The checked-in official resolver is the exception explicitly described in VRChat's [source-control documentation](https://vcc.docs.vrchat.com/vpm/source-control/).

Package data was retrieved from the [official listing](https://vrchat.github.io/packages/index.json) on 3 December 2026.

| Package | Version | Official archive SHA-256 |
| --- | --- | --- |
| Base | 3.10.6 | `c1f891298905e80c5b0c4bcd4f8e48303bf27ec04a0826256b7b532884c9f9c9` |
| Avatars | 3.10.6 | `4c9086b0726711cac03bf7bffce24118c79961b1590904f22cd5131981f2d1a4` |
| VPM Resolver | 0.1.29 | `81d3ab96bfa4f7a8efd6699f51400ae69a1dea56cddbe623d3e28500f075bcb9` |

Resolver archive: [com.vrchat.core.vpm-resolver-0.1.29.zip](https://github.com/vrchat/packages/releases/download/resolvers/com.vrchat.core.vpm-resolver-0.1.29.zip).

Its original `License.md`, third-party notices, source, binary dependencies, and Unity `.meta` files are preserved. The resolver performs package restoration inside Unity; it is not an avatar runtime dependency.
