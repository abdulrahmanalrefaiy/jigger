// Kai Dashboard – 3D scene + audio alert
const container = document.getElementById('scene-container');
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0b0b1d);
const camera = new THREE.PerspectiveCamera(75, window.innerWidth/window.innerHeight, 0.1, 1000);
const renderer = new THREE.WebGLRenderer({antialias:true});
renderer.setSize(window.innerWidth, window.innerHeight);
container.appendChild(renderer.domElement);
// Light
const ambient = new THREE.AmbientLight(0xffffff, 0.6);
scene.add(ambient);
const point = new THREE.PointLight(0x00ffff, 1);
point.position.set(5,5,5);
scene.add(point);
// Rotating cube (Champagne Gold)
const geometry = new THREE.BoxGeometry(2,2,2);
const material = new THREE.MeshStandardMaterial({color:0xffcc00, metalness:0.7, roughness:0.2});
const cube = new THREE.Mesh(geometry, material);
scene.add(cube);
camera.position.z = 5;
function animate(){
  requestAnimationFrame(animate);
  cube.rotation.x += 0.01;
  cube.rotation.y += 0.015;
  renderer.render(scene, camera);
}
animate();
// Responsive
window.addEventListener('resize',()=>{
  camera.aspect = window.innerWidth/window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});
// Audio alert
let audioCtx;
let buffer;
fetch('assets/notification.wav')
  .then(r=>r.arrayBuffer())
  .then(arr=>{audioCtx = new (window.AudioContext||window.webkitAudioContext)();
               return audioCtx.decodeAudioData(arr);})
  .then(buf=>{buffer = buf;});
document.getElementById('alert-btn').addEventListener('click',()=>{
  if(!buffer) return;
  const source = audioCtx.createBufferSource();
  source.buffer = buffer;
  source.connect(audioCtx.destination);
  source.start(0);
});