/* GeoScan GS-SLAM Studio — 三维/四维高斯点云查看器
 * 依赖 three.js r144（本地 vendor），其余全部原生实现。
 */
(function () {
  'use strict';

  const canvas = document.getElementById('glcanvas');
  const viewport = document.getElementById('viewport');
  const $ = (id) => document.getElementById(id);

  // ---------- 渲染基础 ----------
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.setClearColor(0x0a0f15, 1);

  const scene = new THREE.Scene();
  scene.fog = new THREE.FogExp2(0x0a0f15, 0.02);

  const camera = new THREE.PerspectiveCamera(55, 1, 0.01, 1000);
  camera.position.set(0, 0, 4);

  // ---------- 轻量轨道控制器（不依赖 OrbitControls）----------
  const orbit = {
    target: new THREE.Vector3(0, 0, 0),
    radius: 4, theta: 0.6, phi: 1.2,
    dragging: false, panning: false, lastX: 0, lastY: 0,
    autoRotate: false,
    update() {
      if (this.autoRotate) this.theta += 0.0025;
      const s = Math.sin(this.phi);
      camera.position.set(
        this.target.x + this.radius * s * Math.sin(this.theta),
        this.target.y + this.radius * Math.cos(this.phi),
        this.target.z + this.radius * s * Math.cos(this.theta)
      );
      camera.lookAt(this.target);
    },
    fit(box) {
      const size = box.getSize(new THREE.Vector3());
      const center = box.getCenter(new THREE.Vector3());
      this.target.copy(center);
      const maxDim = Math.max(size.x, size.y, size.z) || 1;
      this.radius = maxDim * 1.25;
      this.update();
    }
  };
  canvas.addEventListener('mousedown', (e) => {
    orbit.dragging = true;
    orbit.panning = e.button === 2;
    orbit.lastX = e.clientX; orbit.lastY = e.clientY;
  });
  window.addEventListener('mouseup', () => { orbit.dragging = false; orbit.panning = false; });
  window.addEventListener('mousemove', (e) => {
    if (!orbit.dragging) return;
    const dx = e.clientX - orbit.lastX, dy = e.clientY - orbit.lastY;
    orbit.lastX = e.clientX; orbit.lastY = e.clientY;
    if (orbit.panning) {
      const scale = orbit.radius * 0.0015;
      const right = new THREE.Vector3().setFromMatrixColumn(camera.matrix, 0);
      const up = new THREE.Vector3().setFromMatrixColumn(camera.matrix, 1);
      orbit.target.addScaledVector(right, -dx * scale);
      orbit.target.addScaledVector(up, dy * scale);
    } else {
      orbit.theta -= dx * 0.005;
      orbit.phi = Math.max(0.05, Math.min(Math.PI - 0.05, orbit.phi - dy * 0.005));
    }
  });
  canvas.addEventListener('wheel', (e) => {
    e.preventDefault();
    orbit.radius = Math.max(0.1, orbit.radius * (e.deltaY > 0 ? 1.1 : 0.9));
  }, { passive: false });
  canvas.addEventListener('contextmenu', (e) => e.preventDefault());

  // 辅助对象
  const grid = new THREE.GridHelper(10, 20, 0x2a4358, 0x1a2a38);
  grid.position.y = -1.2;
  scene.add(grid);
  const axes = new THREE.AxesHelper(0.6);
  scene.add(axes);

  let pointsObj = null;
  let trajObj = null;
  let currentMeta = null;
  const binCache = {};

  // ---------- 二进制点云解析 ----------
  // 格式: [uint32 MAGIC][uint32 count][每点: f32 x,y,z + u8 r,g,b]
  function parsePointBin(buf) {
    const dv = new DataView(buf);
    const magic = dv.getUint32(0, true);
    if (magic !== 0x50434C44) throw new Error('bad point bin magic');
    const count = dv.getUint32(4, true);
    const positions = new Float32Array(count * 3);
    const colors = new Uint8Array(count * 3);
    let off = 8;
    for (let i = 0; i < count; i++) {
      positions[i * 3] = dv.getFloat32(off, true);
      positions[i * 3 + 1] = dv.getFloat32(off + 4, true);
      positions[i * 3 + 2] = dv.getFloat32(off + 8, true);
      colors[i * 3] = dv.getUint8(off + 12);
      colors[i * 3 + 1] = dv.getUint8(off + 13);
      colors[i * 3 + 2] = dv.getUint8(off + 14);
      off += 15;
    }
    return { positions, colors, count };
  }

  function buildPoints(data, pointSize) {
    const geo = new THREE.BufferGeometry();
    geo.setAttribute('position', new THREE.BufferAttribute(data.positions, 3));
    geo.setAttribute('color', new THREE.BufferAttribute(data.colors, 3, true));
    const mat = new THREE.PointsMaterial({
      size: pointSize, vertexColors: true, sizeAttenuation: true,
      transparent: true, opacity: 0.95, depthWrite: false
    });
    return new THREE.Points(geo, mat);
  }

  function setPoints(data) {
    if (pointsObj) { scene.remove(pointsObj); pointsObj.geometry.dispose(); pointsObj.material.dispose(); }
    pointsObj = buildPoints(data, parseFloat($('opt-pointsize').value));
    scene.add(pointsObj);
    const box = new THREE.Box3().setFromBufferAttribute(pointsObj.geometry.getAttribute('position'));
    orbit.fit(box);
    $('s-points').textContent = data.count.toLocaleString();
  }

  async function loadBin(url) {
    if (binCache[url]) return binCache[url];
    // 加 cache-buster 避免静态服务器/浏览器缓存了旧的空响应
    const res = await fetch(url + (url.includes('?') ? '&' : '?') + 'v=' + Date.now(), { cache: 'no-store' });
    if (!res.ok) throw new Error('HTTP ' + res.status + ' @ ' + url);
    const buf = await res.arrayBuffer();
    if (buf.byteLength < 8) throw new Error('空数据 @ ' + url);
    const parsed = parsePointBin(buf);
    binCache[url] = parsed;
    return parsed;
  }

  function clearTraj() {
    if (trajObj) { scene.remove(trajObj); trajObj.geometry.dispose(); trajObj.material.dispose(); trajObj = null; }
  }

  function buildTraj(xyzList, color, closed) {
    const pts = xyzList.map(p => new THREE.Vector3(p[0], p[1], p[2]));
    const geo = new THREE.BufferGeometry().setFromPoints(pts);
    const mat = new THREE.LineBasicMaterial({ color, transparent: true, opacity: 0.9 });
    return closed ? new THREE.LineLoop(geo, mat) : new THREE.Line(geo, mat);
  }

  // ---------- 场景定义 ----------
  let manifest = null;
  let playing = false, playTimer = null, curFrame = 0;

  const SCENES = [
    { key: 'static_3dgs', icon: '◈', name: '3DGS · Lego',
      sub: '静态高斯 · 297K → 12万点', metaFile: 'static_meta.json',
      bin: 'static_3dgs.bin', traj: 'static_cameras.json', trajColor: 0x3fa9f5 },
    { key: 'dynamic_4dgs', icon: '◉', name: '4DGS · Bouncing',
      sub: '动态高斯 · 20 时间帧', metaFile: 'dynamic_meta.json',
      traj: 'dynamic_cameras.json', trajColor: 0xf5b942 },
    { key: 'fastlio2_cloud', icon: '✦', name: 'FAST-LIVO2 实扫',
      sub: '激光点云 · 强度着色', metaFile: 'fastlio2_meta.json',
      bin: 'fastlio2_cloud.bin', traj: 'fastlio2_trajectory.json', trajColor: 0x2ee6a8 }
  ];

  function renderSceneList() {
    const el = $('scene-list');
    el.innerHTML = '';
    SCENES.forEach(sc => {
      const card = document.createElement('div');
      card.className = 'scene-card';
      card.dataset.key = sc.key;
      card.innerHTML = `<div class="scene-icon" style="color:${'#'+sc.trajColor.toString(16).padStart(6,'0')}">${sc.icon}</div>
        <div class="scene-info"><b>${sc.name}</b><small>${sc.sub}</small></div>`;
      card.onclick = () => loadScene(sc);
      el.appendChild(card);
    });
  }

  async function loadScene(sc) {
    showLoading('加载 ' + sc.name + ' …');
    stopPlay();
    document.querySelectorAll('.scene-card').forEach(c =>
      c.classList.toggle('active', c.dataset.key === sc.key));
    $('s-scene').textContent = sc.name.split('·')[0].trim();
    try {
      const meta = await (await fetch('data/' + sc.metaFile)).json();
      currentMeta = meta;
      $('scene-desc').textContent = meta.desc || '';
      renderLegend(meta);

      if (sc.key === 'dynamic_4dgs') {
        $('dynamic-panel').style.display = 'block';
        const slider = $('time-slider');
        slider.max = meta.frames - 1;
        curFrame = 0; slider.value = 0;
        updateTimeLabel();
        await loadFrame(0, sc, meta);
      } else {
        $('dynamic-panel').style.display = 'none';
        const data = await loadBin('data/' + sc.bin);
        setPoints(data);
        await loadTrajectory(sc);
      }
      $('status-text').textContent = '已加载：' + sc.name;
    } catch (e) {
      $('status-text').textContent = '加载失败：' + e.message;
      console.error(e);
    } finally {
      hideLoading();
    }
  }

  async function loadFrame(t, sc, meta) {
    const file = meta.frame_files[t].file;
    const data = await loadBin('data/' + file);
    setPoints(data);
    if ($('opt-trajectory').checked) await loadTrajectory(sc);
  }

  async function loadTrajectory(sc) {
    clearTraj();
    if (!$('opt-trajectory').checked) return;
    try {
      const j = await (await fetch('data/' + sc.traj)).json();
      const xyz = Array.isArray(j) ? j : j.xyz;
      trajObj = buildTraj(xyz, sc.trajColor, false);
      if (trajObj) scene.add(trajObj);
    } catch (e) { console.warn('traj load skipped:', e.message); }
  }

  function renderLegend(meta) {
    const el = $('legend');
    el.innerHTML = '';
    if (meta.color_mode === 'intensity') {
      el.innerHTML = '<span>低反射 ▁▂▃▄▅▆▇ 高反射（灰度=激光强度）</span>';
    } else {
      el.innerHTML = '<span>RGB = 高斯球谐颜色</span>';
    }
    el.innerHTML += `<span>点数 ${(meta.points||0).toLocaleString()}</span>`;
  }

  // ---------- 时间轴播放 ----------
  function updateTimeLabel() {
    const meta = currentMeta;
    if (!meta) return;
    $('time-label').textContent = curFrame + ' / ' + (meta.frames - 1);
  }
  function stopPlay() {
    playing = false;
    if (playTimer) { clearInterval(playTimer); playTimer = null; }
    $('play-btn').textContent = '▶';
  }
  $('play-btn').onclick = () => {
    if (playing) { stopPlay(); return; }
    if (!currentMeta || currentMeta.kind !== 'dynamic_4dgs') return;
    playing = true; $('play-btn').textContent = '❚❚';
    playTimer = setInterval(async () => {
      const meta = currentMeta, sc = SCENES[1];
      curFrame = (curFrame + 1) % meta.frames;
      $('time-slider').value = curFrame;
      updateTimeLabel();
      await loadFrame(curFrame, sc, meta);
    }, 300);
  };
  $('time-slider').oninput = async (e) => {
    stopPlay();
    curFrame = parseInt(e.target.value);
    updateTimeLabel();
    if (currentMeta && currentMeta.kind === 'dynamic_4dgs')
      await loadFrame(curFrame, SCENES[1], currentMeta);
  };

  // ---------- 选项绑定 ----------
  $('opt-trajectory').onchange = () => {
    const sc = SCENES.find(s => s.key === (currentMeta && currentMeta.kind));
    const map = { static_3dgs: SCENES[0], dynamic_4dgs: SCENES[1], fastlio2_cloud: SCENES[2] };
    loadTrajectory(map[currentMeta.kind] || SCENES[0]);
  };
  $('opt-grid').onchange = (e) => { grid.visible = e.target.checked; axes.visible = e.target.checked; };
  $('opt-autorotate').onchange = (e) => { orbit.autoRotate = e.target.checked; };
  $('opt-pointsize').oninput = (e) => {
    if (pointsObj) pointsObj.material.size = parseFloat(e.target.value);
  };

  // 扫描动画：一条竖线周期扫过视口，模拟扫描仪逐线采集
  const scanLine = document.createElement('div');
  scanLine.className = 'scan-line';
  $('scan-overlay').appendChild(scanLine);
  let scanX = 0, scanDir = 1, scanOn = false;
  $('opt-scan').onchange = (e) => { scanOn = e.target.checked; scanLine.style.opacity = scanOn ? '1' : '0'; };

  // ---------- 主循环 ----------
  let frames = 0, lastFpsT = performance.now();
  function resize() {
    const w = viewport.clientWidth, h = viewport.clientHeight;
    renderer.setSize(w, h, false);
    camera.aspect = w / h;
    camera.updateProjectionMatrix();
  }
  window.addEventListener('resize', resize);
  resize();

  function animate() {
    requestAnimationFrame(animate);
    orbit.update();
    renderer.render(scene, camera);
    frames++;
    const now = performance.now();
    if (now - lastFpsT >= 1000) {
      $('s-fps').textContent = frames;
      frames = 0; lastFpsT = now;
    }
    if (scanOn) {
      scanX += 4 * scanDir;
      const w = viewport.clientWidth;
      if (scanX > w) { scanX = w; scanDir = -1; }
      if (scanX < 0) { scanX = 0; scanDir = 1; }
      scanLine.style.left = scanX + 'px';
    }
  }
  animate();

  function showLoading(t) { $('loading-text').textContent = t; $('loading').classList.remove('hidden'); }
  function hideLoading() { $('loading').classList.add('hidden'); }

  // ---------- 启动 ----------
  (async function init() {
    renderSceneList();
    try {
      manifest = await (await fetch('data/manifest.json')).json();
    } catch (e) { console.warn('manifest load failed', e); }
    await loadScene(SCENES[0]);
  })();
})();
