import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/addons/libs/meshopt_decoder.module.js';
import { vehicles, type VehicleId } from '../simulation/garage.js';

const modelRoot = import.meta.env.BASE_URL + 'assets/models/';
export const routeAssetRoot = modelRoot + 'v8/';
type Dimension = number | readonly [number, number] | null;
type Dimensions = readonly [Dimension, Dimension, Dimension];

export const riderDimensions: Dimensions = [[.4, .5], 1.4, null];
export const scooterDimensions: Dimensions = [[.4, .9], 1, 1.8];
export const loadRide = (id: VehicleId) => createAssetLoader(modelRoot+'v9/')(
  vehicles[id].model,[0,0,0],vehicles[id].chassis==='bicycle' ? [.49,.91,1.752] : [.622,1,1.8],
).then(model=>model.scene);

export function createAssetLoader(baseUrl=routeAssetRoot) {
  const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
  return async function loadAsset(
    file: string,
    position: readonly [number, number, number] = [0, 0, 0],
    dimensions?: Dimensions,
  ) {
    const url = baseUrl + file;
    try {
      const { scene } = await loader.loadAsync(url);
      scene.traverse((object) => {
        if (!(object instanceof THREE.Mesh)) return;
        const materials = Array.isArray(object.material) ? object.material : [object.material];
        for (const material of materials) {
          for (const key of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'] as const) {
            const texture = material[key];
            if (!texture) continue;
            // WebGLRenderer clamps this to the device's supported maximum.
            // GLTF's default minification filter uses mipmaps, which avoids
            // shimmering on roofs and long oblique facades while traveling.
            texture.anisotropy = Math.max(texture.anisotropy, 4);
            if (!(texture instanceof THREE.CompressedTexture)) {
              texture.generateMipmaps = true;
              texture.minFilter = THREE.LinearMipmapLinearFilter;
              texture.magFilter = THREE.LinearFilter;
            }
          }
        }
      });
      const bounds = new THREE.Box3().setFromObject(scene, true);
      const size = bounds.getSize(new THREE.Vector3()).toArray();
      if (bounds.isEmpty() || size.some((number) => !Number.isFinite(number))) {
        throw new Error('Empty or non-finite bounding box');
      }
      if (dimensions) {
        const outOfRange = dimensions.some((expected, index) => {
          if (expected === null) return false;
          const [min, max] = typeof expected === 'number' ? [expected, expected] : expected;
          return size[index]! < min - .015 || size[index]! > max + .015;
        });
        const center = bounds.getCenter(new THREE.Vector3());
        if (outOfRange || Math.abs(bounds.min.y) > .015 || Math.abs(center.x) > .015 || Math.abs(center.z) > .015) {
          throw new Error(`Invalid meter-scale dimensions or pivot [${size.join(', ')}]`);
        }
      }
      let meshCount = 0;
      let instances = 0;
      const materialSlots = new Set<string>();
      const textureSlots = new Set<THREE.Texture>();
      const textureSamplerAudit = new Map<THREE.Texture, {
        name: string; anisotropy: number; minFilter: number; generateMipmaps: boolean; compressed: boolean;
      }>();
      const lodLevels = new Set<string>();
      const lodNames = new Set<string>();
      scene.traverse((object) => {
        // Blender appends suffixes such as `.001` when duplicating LOD roots.
        // Match the stable LOD prefix while accepting those generated suffixes.
        if (/lod/i.test(object.name)) lodNames.add(object.name);
        // GLTFLoader normalizes Blender's `LOD0.001` to names such as
        // `LOD0001`, so the generated numeric suffix may lose its separator.
        const lod = object.name.match(/\bLOD([012])(?:\d+)?\b/i);
        if (lod) lodLevels.add(`LOD${lod[1]}`);
        if (object instanceof THREE.Mesh) {
          meshCount++;
          instances += object instanceof THREE.InstancedMesh ? object.count : 1;
          const materials = Array.isArray(object.material) ? object.material : [object.material];
          materials.forEach((material) => {
            materialSlots.add(material.name || material.type);
            for (const key of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap'] as const) {
              const texture = material[key];
              if (texture) textureSlots.add(texture);
              if (texture && !textureSamplerAudit.has(texture)) {
                textureSamplerAudit.set(texture, {
                  name: texture.name || key,
                  anisotropy: texture.anisotropy,
                  minFilter: texture.minFilter,
                  generateMipmaps: texture.generateMipmaps,
                  compressed: texture instanceof THREE.CompressedTexture,
                });
              }
            }
          });
        }
      });
      if (file === 'taikoo-street.glb') {
        const boundsValid = size[0]! >= 18 && size[0]! <= 24
          && size[1]! >= 9 && size[1]! <= 13
          && size[2]! >= 18 && size[2]! <= 25;
        if (!boundsValid || meshCount < 25 || materialSlots.size < 16 || textureSlots.size < 10
          || JSON.stringify([...lodLevels].sort()) !== JSON.stringify(['LOD0', 'LOD1', 'LOD2'])) {
          throw new Error(`Taikoo L2 GLB audit failed. Size ${size.join(' × ')}, ${meshCount} meshes, ${materialSlots} materials, ${textureSlots} textures, LODs ${[...lodLevels].join(',')}`);
        }
      }
      scene.position.set(...position);
      const report = {
        url, size, minimum: bounds.min.toArray(), maximum: bounds.max.toArray(), position,
        meshCount, instances, materialSlots: materialSlots.size, textureSlots: textureSlots.size,
        textureSampling: [...textureSamplerAudit.values()],
        lodLevels: [...lodLevels].sort(), lodNames: [...lodNames].sort(),
      };
      console.info('[蓉城Online GLB]', report);
      if (typeof window !== 'undefined') {
        window.dispatchEvent(new CustomEvent('chengdu-glb-audited', { detail: report }));
      }
      return { scene, report };
    } catch (cause) {
      const detail = cause instanceof Error ? `：${cause.message}` : '';
      throw new Error(`无法加载或校验模型 ${url}${detail}`, { cause });
    }
  };
}
