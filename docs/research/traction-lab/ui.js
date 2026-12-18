// SPDX-License-Identifier: AGPL-3.0-or-later
const el = id => document.getElementById(id);
let car = new Drive(), sound, enabled = false, started = false, command = 0;
const mix = {chopper:.8, mechanical:.65, on:false};
function audioState(on) {
  enabled = on;
  mix.on = on;
  el('audio').setAttribute('aria-pressed',String(on));
  el('audio').querySelector('span').textContent = on ? 'Sound on' : 'Sound off';
  el('audio').querySelector('use').setAttribute('href',on ? '#volume' : '#mute');
  el('status').textContent = on ? 'Audio active' : 'Muted';
}
async function toggleSound() {
  started = true;
  audioState(!enabled);
  try {
    sound ??= new Sound();
    await Promise.all([sound.ctx.resume(),sound.ready]);
    sound.update(car,mix);
  } catch (error) {
    audioState(false);
    el('status').textContent = 'Audio unavailable';
    console.error(error);
  }
}
function setCommand(value) {
  if (value && !started) toggleSound();
  command = value;
  el('demand').value = Math.round(command * (car.tv3 ? 7 : 100));
}
function runningGear() {
  mix.ktBox = car.tv3 && el('ktBox').checked;
  el('gearOption').hidden = !car.tv3;
  el('tip').hidden = car.tv3;
  const label = mix.ktBox ? 'KT8 motor & wheels' : 'T3 motor & wheels';
  el('wheelLabel').textContent = label;
  el('wheel').setAttribute('aria-label', label+' volume');
}
el('ktBox').onchange = runningGear;
function select(tv3) {
  if (tv3 === car.tv3) return;
  const s = car.s;
  car = new Drive(tv3,car.v);
  car.s = s;
  runningGear();
  el('tv1').setAttribute('aria-pressed',String(!tv3));
  el('tv3').setAttribute('aria-pressed',String(tv3));
  el('spec').textContent = tv3 ? '600 V DC  /  4 bogies  /  8 × TE 023' : '600 V DC  /  2 bogies  /  4 × TE 022';
  const max = tv3 ? 7 : 100;
  el('demand').min = -max;
  el('demand').max = max;
  setCommand(tv3 && command ? Math.sign(command) * Math.max(1,Math.round(Math.abs(command)*7))/7 : command);
}
el('tv1').onclick = () => select(false);
el('tv3').onclick = () => select(true);
el('audio').onclick = toggleSound;
el('about').onclick = () => el('notes').showModal();
el('reset').onclick = () => { car = new Drive(car.tv3); setCommand(0); };
el('power').onclick = () => setCommand(1);
el('coast').onclick = () => setCommand(0);
el('brake').onclick = () => setCommand(-1);
el('demand').oninput = e => setCommand(e.target.valueAsNumber / Number(e.target.max));
for (const [id, key] of [['elec','chopper'],['wheel','mechanical']]) {
  const input = el(id);
  input.oninput = () => {
    mix[key] = input.valueAsNumber / 100;
    el(id+'Out').value = input.value+'%';
    input.style.setProperty('--p',input.value+'%');
  };
  input.oninput();
}
document.addEventListener('keydown',e => {
  if (el('notes').open || e.ctrlKey || e.metaKey || e.altKey) return;
  const value = {KeyW:1, KeyS:-1, Space:0}[e.code];
  if (value === undefined) return;
  if (e.code === 'Space' && e.target.matches('button:focus-visible, #ktBox') && !e.target.closest('.commands')) return;
  e.preventDefault();
  setCommand(value);
});
const canvas = el('wave'), ctx2 = canvas.getContext('2d');
function plot(m) {
  const w = Math.round(canvas.clientWidth*devicePixelRatio), h = Math.round(canvas.clientHeight*devicePixelRatio);
  if (canvas.width !== w || canvas.height !== h) {canvas.width = w; canvas.height = h;}
  ctx2.clearRect(0,0,w,h);
  ctx2.fillStyle = '#384955';
  for(let i=0;i<5;i++) ctx2.fillRect(0,i*(h-1)/4,w,1);
  for(let i=0;i<=20;i++) ctx2.fillRect(i*(w-1)/20,0,1,h);
  ctx2.beginPath();
  for(let x=0;x<w;x++){
    const ripple = m.hz ? triangle((.02*m.hz*x/w)%1,m.duty) : 0;
    ctx2.lineTo(x,h*(.5 - .44*ripple*m.band/54));
  }
  ctx2.strokeStyle = '#75ebce';
  ctx2.lineWidth = devicePixelRatio*2;
  ctx2.stroke();
}
function render() {
  const mode = car.brake ? (car.v ? 'Braking' : 'Held') : command ?
    (car.shunts ? 'J2 shunt · '+car.shunts+'/4' : 'Power') : (car.v ? 'Coasting' : 'Stopped');
  const value = !command ? 'Neutral' : car.tv3 ? 'Step '+car.step+' / 7' : Math.round(Math.abs(command)*100)+'%';
  if(el('mode').textContent !== mode) el('mode').textContent = mode;
  el('setpoint').textContent = value;
  el('demand').setAttribute('aria-valuetext', mode+' '+value);
  el('speed').textContent = (3.6 * car.v).toFixed(1);
  el('amps').textContent = Math.round(car.i);
  el('hz').textContent = Math.round(car.hz);
  el('duty').textContent = Math.round(car.duty*100)+'% duty';
  drawScene(car);
  plot(car);
}
let last = performance.now();
function frame(now) {
  let dt = limit((now-last)/1000,.1);
  last = now;
  while (dt > 0) {
    const slice = Math.min(dt,.005);
    car.update(slice,command);
    dt -= slice;
  }
  if (sound) sound.update(car,mix);
  render();
  requestAnimationFrame(frame);
}
document.addEventListener('visibilitychange',() => {
  if (document.hidden && sound) sound.ctx.suspend();
  else if (enabled && sound) sound.ctx.resume();
});
requestAnimationFrame(frame);
