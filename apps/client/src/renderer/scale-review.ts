import * as THREE from 'three';
import { chengduCamera, createFollowCameraState, updateFollowCamera } from './camera.js';
import { createAssetLoader, riderDimensions, scooterDimensions } from './chengdu-assets.js';

export async function createScaleReview(container: HTMLElement): Promise<void> {
  const load = createAssetLoader();
  const distance = chengduCamera.distance;
  const assets = await Promise.all([
    load('rider.glb', [0, 0, 0], riderDimensions),
    load('scooter.glb', [1.2, 0, .15], scooterDimensions),
    load('scale/door.glb', [-3, 0, -3.4], [null, 2.8, null]),
    load('scale/taikoo.glb', [-6, 0, -7.4], [null, 10, null]),
    load('scale/commercial.glb', [11.6, 0, -48], [null, 25, null]),
    load('scale/road.glb', [0, -.16, -12], [14, null, null]),
  ]);
  const [rider, scooter] = assets;
  if (Math.max(rider.report.size[0], scooter.report.size[0]) > .9) {
    throw new Error('骑手与电摩组合超过 0.9 米宽');
  }
  scooter.scene.rotation.y = .85;
  const scene = new THREE.Scene();
  scene.background = new THREE.Color('#c9dce3');
  scene.fog = new THREE.Fog('#c9dce3', 32, 90);
  scene.add(...assets.map(({ scene }) => scene));
  scene.add(new THREE.HemisphereLight('#eef6ff', '#ad9580', 1.8));
  const light = new THREE.DirectionalLight('#ffedce', 2.05);
  light.position.set(-19, 26, 14);
  scene.add(light);
  const apron = new THREE.Mesh(
    new THREE.PlaneGeometry(140, 100),
    new THREE.MeshStandardMaterial({ color: '#a69b89', roughness: .95 }),
  );
  apron.rotation.x = -Math.PI / 2;
  apron.position.y = -.19;
  scene.add(apron);
  const camera = new THREE.PerspectiveCamera(chengduCamera.fov, 1, .1, 145);
  updateFollowCamera(camera, { x: 0, z: 0 }, 0, 0, createFollowCameraState(), 0, chengduCamera);
  // Raise the calibration aim enough to show the roof of the 25 m reference.
  camera.lookAt(0, 3.5, -15);
  const renderer = new THREE.WebGLRenderer({ antialias: true });
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.ACESFilmicToneMapping;
  renderer.setPixelRatio(Math.min(1.5, devicePixelRatio));
  renderer.domElement.setAttribute('aria-label', '骑手、店门、太古里、商业楼和道路的米制比例校验');
  container.append(renderer.domElement);
  const label = document.createElement('aside');
  label.className = 'scale-review';
  const title = document.createElement('h1');
  title.textContent = '米制比例校验';
  const list = document.createElement('ul');
  const labels = ['骑手高', '电摩长', '商铺门高', '太古里模块高', '商业楼高', '路幅宽'];
  assets.forEach(({ report }, index) => {
    const dimension = index === 1 ? 2 : index === 5 ? 0 : 1;
    const item = document.createElement('li');
    item.textContent = `${labels[index]} ${report.size[dimension]!.toFixed(2)} m`;
    list.append(item);
  });
  const cameraLine = document.createElement('p');
  const back = document.createElement('a');
  back.textContent = '返回游戏';
  back.href = location.pathname;
  label.append(title, list, cameraLine, back);
  container.append(label);
  function render() {
    const { clientWidth, clientHeight } = container;
    if (!clientWidth || !clientHeight) return;
    camera.aspect = clientWidth / clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(clientWidth, clientHeight);
    renderer.render(scene, camera);
    const [low, high] = [rider.report.minimum[1]!, rider.report.maximum[1]!];
    const streetCamera = camera.clone();
    updateFollowCamera(streetCamera, { x: 0, z: 0 }, 0, 0, createFollowCameraState(), 0, chengduCamera);
    streetCamera.updateMatrixWorld();
    const screenRatio = Math.abs(new THREE.Vector3(0, high, 0).project(streetCamera).y
      - new THREE.Vector3(0, low, 0).project(streetCamera).y) / 2;
    cameraLine.textContent = `后距 ${distance} m · 高 ${chengduCamera.height} m · 视角 ${camera.fov}° · 骑手占屏高 ${(100 * screenRatio).toFixed(1)}%`;
    container.dataset.scaleReport = JSON.stringify({
      assets: assets.map(({ report }) => report), screenRatio,
      camera: { distance, height: chengduCamera.height, fov: camera.fov },
    });
  }
  new ResizeObserver(render).observe(container);
  render();
  container.dataset.cityLayout = 'scale-review';
}
