// SPDX-License-Identifier: AGPL-3.0-or-later
const el = id => document.getElementById(id);
const decimal = (n, digits) => (digits === undefined ? String(n) : n.toFixed(digits)).replace('.', ',');
let car = new Drive(), sound, enabled = false, started = false, command = 0;
const preferences = {kt8d5:1,t6b5:1};
let elapsed = null;
const mix = {chopper:.8, mechanical:.65, on:false};
function audioState(on) {
  enabled = on;
  mix.on = on;
  el('audio').setAttribute('aria-pressed',String(on));
  el('audio').querySelector('span').textContent = on ? 'Vypnout zvuk' : 'Zapnout zvuk';
  el('audio').querySelector('use').setAttribute('href',on ? '#volume' : '#mute');
  el('status').textContent = on ? 'Zvuk zapnutý' : 'Ztlumeno';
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
    el('status').textContent = 'Zvuk není dostupný';
    console.error(error);
  }
}
function endRun() {
  elapsed = null;
  el('run').textContent = 'Zkušební jízda';
  el('run').setAttribute('aria-pressed','false');
}
function setCommand(value, automatic = false) {
  if (!automatic && elapsed !== null) endRun();
  if (value && !started) toggleSound();
  command = value;
  el('demand').value = Math.round(command * (car.tv3 ? 7 : 100));
}
function runningGear() {
  mix.shared = el('shared').checked;
  const label = car.tv3 && !mix.shared ? 'Dvoustupňová převodovka a kola' : 'Motory a kola T3';
  el('wheelLabel').textContent = label;
  el('wheel').setAttribute('aria-label', 'Hlasitost – '+label);
}
el('shared').onchange = runningGear;
function setBlend(percent) {
  if (!car.tv3) return;
  el('blend').value = percent;
  preferences[car.type] = slider('blend') / 100;
  car.setBlend(preferences[car.type]);
  const label = percent === 0 ? 'Vzorek 2' : percent === 100 ? 'Vzorek 3' : (100-percent)+' % / '+percent+' %';
  el('blendLabel').value = label;
  el('blend').setAttribute('aria-valuetext', 'Podíl vzorku 3 je '+percent+' %');
  el('sample2').setAttribute('aria-pressed', percent === 0);
  el('sample3').setAttribute('aria-pressed', percent === 100);
}
el('blend').oninput = e => setBlend(e.target.valueAsNumber);
el('sample2').onclick = () => setBlend(0);
el('sample3').onclick = () => setBlend(100);
function applyLoop() {
  const mh = slider('loop');
  if (!car.tv3) car.loopMH = mh;
  el('loopValue').value = decimal(mh)+' mH';
  el('loop').setAttribute('aria-valuetext',decimal(mh)+' mH');
  el('original').setAttribute('aria-pressed',mh === 9);
  el('lower').setAttribute('aria-pressed',mh === 18);
  el('predicted').textContent = Math.round(Math.min(400,150000/(mh*36)))+' Hz';
}
el('loop').oninput = applyLoop;
el('original').onclick = () => { el('loop').value = 9; applyLoop(); };
el('lower').onclick = () => { el('loop').value = 18; applyLoop(); };
function select(type) {
  if (!Object.hasOwn(cars,type)) return;
  const previous = car;
  if (type !== previous.type) {
    car = new Drive(type, previous.v);
    car.s = previous.s;
  }
  el('tune').hidden = car.tv3;
  if (!car.tv3) applyLoop();
  el('voices').hidden = !car.tv3;
  el('rates').replaceChildren(...car.bogies.map((_,j) => {
    const box = document.createElement('div');
    box.innerHTML = '<span>Podvozek '+(j+1)+'</span><b>0,0</b>';
    return box;
  }));
  if (car.tv3) setBlend(Math.round(100*preferences[type]));
  runningGear();
  for (const id of Object.keys(cars)) el(id).setAttribute('aria-pressed',String(id === type));
  const {equipment, groups, motor, name} = car.spec;
  el('spec').textContent = equipment+'  /  '+groups+' podvozky  /  '+(2*groups)+' × '+motor;
  el('scene').setAttribute('aria-label','Tramvaj Tatra '+name+' v pražské ulici');
  const max = car.tv3 ? 7 : 100;
  el('demand').min = -max;
  el('demand').max = max;
  setCommand(car.tv3 && command ? Math.sign(command) * Math.max(1,Math.round(Math.abs(command)*7))/7 : command);
  showGears();
}
for (const type of Object.keys(cars)) el(type).onclick = () => select(type);
el('audio').onclick = toggleSound;
el('about').onclick = () => el('notes').showModal();
function reset() {
  car = new Drive(car.type,0,car.blend);
  if (!car.tv3) applyLoop();
  setCommand(0);
  el('lock').checked = false;
}
el('reset').onclick = reset;
el('run').onclick = () => {
  const running = elapsed !== null;
  reset();
  if (running) return;
  if (!enabled) toggleSound();
  elapsed = 0;
  setCommand(1,true);
  el('run').textContent = 'Ukončit jízdu';
  el('run').setAttribute('aria-pressed','true');
};
el('power').onclick = () => setCommand(1);
el('coast').onclick = () => setCommand(0);
el('brake').onclick = () => setCommand(-1);
el('demand').oninput = e => setCommand(e.target.valueAsNumber / Number(e.target.max));
for (const [id, key] of [['elec','chopper'],['wheel','mechanical']]) {
  const input = el(id);
  input.oninput = () => {
    mix[key] = input.valueAsNumber / 100;
    el(id+'Out').value = input.value+' %';
    input.style.setProperty('--p',input.value+'%');
  };
  input.oninput();
}
document.addEventListener('keydown',e => {
  if (el('notes').open || e.ctrlKey || e.metaKey || e.altKey) return;
  const value = {KeyW:1, KeyS:-1, Space:0}[e.code];
  if (value === undefined) return;
  if (e.code === 'Space' && e.target.matches('button:focus-visible, input[type=checkbox]') && !e.target.closest('.commands')) return;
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
  const mode = car.brake ? (car.v ? 'Brzdění' : 'Zabrzděno') : command ?
    (car.shunts ? 'Sepnuto J2 · '+car.shunts+'/'+car.groups : 'Jízda') : (car.v ? 'Výběh' : 'V klidu');
  let value = !command ? 'Nulová poloha' : car.tv3 ? 'Stupeň '+car.step+' / 7' : Math.round(Math.abs(command)*100)+' %';
  if (car.type === 't6b5' && car.step) {
    const angles = car.brake ? car.spec.brakeAngles : car.spec.driveAngles;
    value += ' · ≈'+decimal(angles[car.step])+'°';
  }
  if(el('mode').textContent !== mode) el('mode').textContent = mode;
  el('setpoint').textContent = value;
  el('demand').setAttribute('aria-valuetext', mode+' '+value);
  el('speed').textContent = decimal(3.6 * car.v,1);
  el('amps').textContent = Math.round(car.i);
  el('hz').textContent = Math.round(car.hz);
  el('duty').textContent = 'Střída '+Math.round(car.duty*100)+' %';
  car.bogies.forEach((b,j) => {
    const display = el('rates').children[j].lastChild;
    const value = decimal(Math.min(400,b.hz*car.detune[j]),1);
    if (display.textContent !== value) display.textContent = value;
  });
  drawScene(car);
  plot(car);
}
function slider(id) {
  const input = el(id);
  const x = input.valueAsNumber;
  input.style.setProperty('--p',100*(x-input.min)/(input.max-input.min)+'%');
  return x;
}
function bench() {
  if (elapsed !== null) setCommand(0);
  el('benchValue').value = slider('benchSpeed')+' km/h';
  el('lock').checked = true;
  if (!started) toggleSound();
}
el('benchSpeed').oninput = bench;
el('lock').onchange = () => { if (el('lock').checked) bench(); };
slider('benchSpeed');
function showGears() {
  const speed = slider('roadSpeed');
  el('gearSpeed').value = speed+' km/h';
  el('useSpeed').textContent = 'Poslechnout při '+speed+' km/h';
  el('gearData').replaceChildren(...Object.entries(cars).map(([id,spec]) => {
    const row = document.createElement('tr');
    const {shaft, mesh} = gearTones(speed/3.6, spec.gear);
    if (car.type === id) row.className = 'selected';
    for (const value of [spec.name,decimal(spec.gear,2),Math.round(shaft*60),mesh.map(Math.round).join(' / ')]) {
      row.insertCell().textContent = value;
    }
    return row;
  }));
}
el('roadSpeed').oninput = showGears;
el('useSpeed').onclick = () => {
  el('benchSpeed').value = el('roadSpeed').value;
  setCommand(0);
  el('shared').checked = false;
  runningGear();
  bench();
  if (!enabled) toggleSound();
  window.scrollTo({top:0,behavior:'smooth'});
};

// Full-field chart readings at 100–250 A in 25 A increments.
const chartData = [
  ['TE 022 J', [2170,1945,1775,1670,1570,1500,1430], [125,173,224,277,332,387,445], '#c43827'],
  ['TE 023', te023[0].slice(0,7), [109,157,208,257,309,363,413], '#10776a'],
];
function compareMotors() {
  const amps = slider('compareI');
  el('amperes').value = amps+' A';
  const position = (amps-100)/25;
  const j = Math.min(5,Math.floor(position));
  const read = series => series[j]+(series[j+1]-series[j])*(position-j);
  const x = i => 49+68*i, y = rpm => 130-(rpm-1300)*.10;
  const ticks = [1400,1700,2000,2300];
  let plot = ticks.map(r => line('M49 '+y(r)+'h408','#dae2e6') + label(1,y(r)+5,r,15,'#566874')).join('');
  plot += repeat(7,i => label(x(i)-13,153,100+25*i,15,'#566874'));
  plot += line('M'+x(position)+' 13V131','#536675',1.5);
  el('curvesData').replaceChildren(...chartData.map(([name,rpms,torques,color]) => {
    const rpm = read(rpms), torque = read(torques);
    plot += line('M'+rpms.map((n,i)=>x(i)+' '+y(n)).join('L'),color,3);
    plot += circle(x(position),y(rpm),7,'#fff')+circle(x(position),y(rpm),5,color);
    const row = document.createElement('tr');
    for (const value of [name,Math.round(rpm),Math.round(torque)+' N·m',decimal(rpm*torque*Math.PI/30000,1)+' kW']) {
      row.insertCell().textContent = value;
    }
    return row;
  }));
  el('curves').innerHTML = plot;
}
el('compareI').oninput = compareMotors;
compareMotors();
const initial = location.hash.slice(1);
select(Object.hasOwn(cars,initial) ? initial : 't3m');
window.addEventListener('hashchange', () => select(location.hash.slice(1)));
let last = performance.now();
function frame(now) {
  let dt = limit((now-last)/1000,.1);
  last = now;
  while (dt > 0) {
    const slice = Math.min(dt,.005);
    car.update(slice,command,el('lock').checked ? el('benchSpeed').valueAsNumber / 3.6 : null);
    if (elapsed !== null) {
      elapsed += slice;
      if (elapsed >= 12 && command !== -1) setCommand(-1,true);
      else if (elapsed >= 10 && command === 1) setCommand(0,true);
      if (elapsed >= 12 && !car.v) setCommand(0);
    }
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
