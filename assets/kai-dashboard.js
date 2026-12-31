// Kai Dashboard – 3D background + audio alert
const canvas = document.getElementById('scene');
const renderer = new THREE.WebGLRenderer({canvas, antialias:true});
renderer.setSize(canvas.clientWidth, canvas.clientHeight);
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x0b0b1d);
const camera = new THREE.PerspectiveCamera(45, canvas.clientWidth/canvas.clientHeight, 0.1, 100);
camera.position.set(0,1,3);
// Light
const light = new THREE.PointLight(0x00ffff, 1.5);
light.position.set(2,3,4);
scene.add(light);
// Rotating cube (placeholder for future UI widgets)
const geometry = new THREE.BoxGeometry(1,1,1);
const material = new THREE.MeshStandardMaterial({color:0xffd700, metalness:0.6, roughness:0.2});
const cube = new THREE.Mesh(geometry, material);
scene.add(cube);
function animate(){
  requestAnimationFrame(animate);
  cube.rotation.x += 0.01;
  cube.rotation.y += 0.015;
  renderer.render(scene, camera);
}
animate();
// Audio alert
let audioCtx;
let buffer;
fetch('/assets/notification.wav')
  .then(r=>r.arrayBuffer())
  .then(ab=>audioCtx.decodeAudioData(ab))
  .then(b=>{buffer=b;});
document.getElementById('notifyBtn').addEventListener('click',()=>{
  if(!audioCtx){audioCtx=new (window.AudioContext||window.webkitAudioContext)();}
  const source=audioCtx.createBufferSource();
  source.buffer=buffer;
  source.connect(audioCtx.destination);
  source.start(0);
});
