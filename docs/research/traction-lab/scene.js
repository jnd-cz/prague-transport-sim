// SPDX-License-Identifier: AGPL-3.0-or-later
// Original side elevations. Local drawing coordinates, with the rail at y = 150.
const repeat = (n, fn) => Array.from({length:n}, (_,i) => fn(i)).join('');
const group = (x,y,content,s=1) => `<g transform="translate(${x} ${y}) scale(${s})">${content}</g>`;
const red = '#d93528', ink = '#25323d', cream = '#fff2cd';
const rect = (x,y,w,h,fill,r=0) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}"/>`;
const path = (d,fill=ink,stroke='none',w=1) => `<path d="${d}" fill="${fill}" stroke="${stroke}" stroke-width="${w}"/>`;
const line = (d,color=ink,w=1) => path(d,'none',color,w);
const circle = (x,y,r,f) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${f}"/>`;
const label = (x,y,t,size,color) => `<text x="${x}" y="${y}" font-family="Arial,sans-serif" fill="${color}" font-weight="bold" font-size="${size}">${t}</text>`;
const glass = 'url(#glass)';
function bogie(x) {
  return group(x,0,rect(-51,115,102,19,'#16212a',4) + rect(-41,129,82,10,'#38434a',3)
    + [-33,33].map(a=>group(a,137, circle(0,0,13,'#19242d') + circle(0,0,10,'#6d797e')
      + circle(0,0,8,'#323c46') + circle(0,0,4,'#89939a') + circle(0,0,2,'#303a3f'))).join('')
    + rect(-16,126,32,12,'#515a60',3) + repeat(6,i=>rect(-13+5*i,128,2,8,ink)));
}
function panto(x,h=0) {
  return group(x,0, line(`M-28 37 L25 ${18-h/2} L-13 ${-h} H13 L-25 ${18-h/2} L28 37 M-18 ${-h} h36`,ink,2.4)
    + line(`M-23 ${3-h} l5 -3 h36 l5 3 M-15 35 L8 ${19-h/2} M15 35 L-8 ${19-h/2}`,ink,1.3)
    + rect(-33,35,66,4,ink) + rect(-26,38,5,6,red) + rect(21,38,5,6,red));
}
function windowPane(x,w,tv3) {
  const r = tv3 ? 1 : 5;
  return group(x,56,rect(0,0,w,36,ink,r) + rect(2,2,w-4,32,glass,r-1)
   + path(`M${w*.5} 2 l-12 32 h7 l12 -32Z`,'#a5bac344')
   + rect(2,11,w-4,1.5,ink) + rect(w/2,1,1.4,11,ink)
   + line('M3 33 h'+(w-6),'#879295',1));
}
function door(x,tv3) {
  const count = tv3 ? 2 : 4;
  return group(x,54,rect(0,0,44,74,ink,2) + repeat(count,j=>group(1+42/count*j,1,
    rect(0,0,42/count-1,70,cream,1)+rect(1,3,42/count-3,44,ink,2)
    +rect(2,5,42/count-5,40,glass,1)+rect(0,57,42/count-1,11,red)))
    +rect(1,72,42,2,'#90928a'));
}
function box(x,w) {
  return group(x,31,rect(0,0,w,14,'#53636b',2)+rect(0,1,w,3,'#828f92')
    +repeat(Math.floor(w/4)-2,j=>rect(5+j*4,5,2,8,'#2e3a40')));
}
function under(w) {
  return rect(18,103,w-36,34,ink,4)+rect(24,130,w-48,6,'#151e25')
    +repeat(Math.floor(w/40)-2,j=>rect(42+j*40,125,37,10,'#445056',2));
}
function t3() {
  return under(540)+bogie(153)+bogie(387)+panto(436)+box(165,126)
    +path('M4 96 Q9 54 23 48 Q30 43 50 42 H480 Q514 42 520 54 L536 96 Z','#b3bab7')
    +path('M3 96 L12 60 Q14 52 24 52 H514 Q522 52 525 61 L537 96 Z',cream)
    +path('M4 96 H536 Q542 111 533 123 Q528 129 506 129 H38 Q13 129 7 122 Q0 116 4 96Z',red)
    +path('M6 119 Q17 126 36 126 H508 Q529 126 535 119 L533 125 Q527 132 506 132 H38 Q12 132 6 119','#982e28')
    +path('M4 111 Q9 114 23 114 H518 Q530 114 538 111 V115 Q530 118 518 118 H23 Q9 118 4 115Z',cream)
    +path('M5 92 L14 60 Q15 56 21 56 H25 V92Z M499 56 H515 Q519 56 522 63 L531 92 H499Z',ink)
    +path('M502 59 H514 Q519 59 520 65 L528 89 H502Z M9 89 L16 61 L22 59 V89Z',glass)
    +repeat(4,j=>windowPane(80+j*44,40,false)+windowPane(303+j*36,32,false))
    +[30,255,449].map(x=>door(x,false)).join('')
    +rect(85,59,30,11,'#17232c',1)+label(93,68,'23',10,cream)
    +rect(463,41,20,10,'#233942',1)+label(468,49,'23',9,'#ffd779')
    +label(175,110,'8088',10,cream)+label(502,109,'8088',9,cream)
    +repeat(10,j=>rect(355+j*3,101,1.5,10,'#952b25'))+repeat(3,j=>rect(119+j*44,120,1,7,'#8e2924'))
    +line('M517 70 l19 -4 v13',ink,2)+rect(534,73,4,8,ink,1)
    +rect(532,101,6,7,'#ffdea4',2)+rect(3,102,5,6,'#812429',2)
    +rect(-2,120,17,5,ink,2)+rect(525,120,17,5,ink,2)
    +rect(-8,132,22,4,ink)+rect(528,132,20,4,ink);
}
// ČKD VT6B5 side elevation. 15.3 m body, 7.5 m pivots, 1.9 m wheelbase.
function t6() {
  const doors = [29,230,499].map(x =>
    group(x,0,`<g transform="scale(1.34 1)">${door(0,false)}</g>`)).join('');
  return under(588) + bogie(150) + bogie(438) + panto(430) + box(162,100)
    +path('M4 94 L11 48 Q13 42 23 42 H564 Q572 42 575 50 L584 94 Z','#7a8991')
    +path('M3 96 L11 52 H574 L585 96 Z',cream)
    +path('M3 95 H585 V114 L578 129 H10 L3 114Z',red)
    +rect(4,110,580,4,cream)+rect(11,126,566,5,'#982e28')
    +path('M5 92 L13 56 H25 V92Z M561 56 H572 L580 92 H561Z',ink)
    +path('M8 89 L15 59 H22 V89Z M564 59 H570 L577 89 H564Z',glass)
    +[96,161,296,362,428].map(x=>windowPane(x,60,false)).join('')
    +doors+rect(508,44,37,8,ink)+label(520,51,'5',8,cream)
    +rect(103,59,38,10,ink)+label(118,67,'5',9,cream)
    +label(174,107,'T6B5',10,cream)+label(457,107,'T6B5',10,cream)
    +repeat(15,j=>rect(308+3*j,98,1.7,10,'#962d2b'))
    +line('M570 68 l17 -3 v13',ink,2)+rect(585,74,5,8,ink,1)
    +rect(578,98,8,6,'#ffe098',2)+rect(3,98,6,7,'#852424',1)
    +rect(-2,117,30,6,ink,1)+rect(559,117,30,6,ink,1)
    +rect(-10,132,34,5,ink)+rect(562,132,36,5,ink);
}
function kt8() {
  const end = under(315)+rect(12,40,303,10,'#75818a',2)
    +path('M0 94 L15 50 H315 V98 H0Z',cream)
    +path('M0 95 H315 V128 H7Z',red)+rect(3,112,312,4,cream)
    +path('M3 91 L16 55 H44 V91Z',ink)+path('M8 88 L19 58 H41 V88Z',glass)
    +door(50,true)+door(235,true)+windowPane(283,28,true)
    +repeat(3,i=>windowPane(99+i*45,41,true))+rect(3,121,34,6,ink)
    +rect(2,100,6,7,'#fff2ba')+label(15,108,'9001',10,cream)
    +rect(23,43,22,10,ink)+label(28,51,'17',9,cream)+box(103,117)+rect(-10,132,27,5,ink);
  return under(967)+[155,332,635,812].map(bogie).join('')+end
    +`<g transform="translate(967) scale(-1 1)">${end.replace('9001','').replace('>17<','><')}</g>`
    +label(931,108,'9001',10,cream)+label(928,51,'17',9,cream)
    +rect(337,42,293,10,'#74818b')+rect(337,50,293,46,cream)+rect(337,95,293,33,red)
    +rect(337,112,293,4,cream)+door(461,true)+box(420,122)
    +repeat(3,j=>windowPane(345+j*38,34,true)+windowPane(512+j*38,34,true))
    +[315,630].map(x=>rect(x,47,22,82,ink)+repeat(5,i=>rect(x+1+i*4,48,2,80,'#56626a'))).join('')
    +panto(265,30)+panto(702,30);
}

function skyline() {
  const rand = rng(23);
  const city = repeat(54, i => {
    const h = Math.round(22+rand()*43), w = 36+Math.floor(rand()*18);
    return group(i*40,-h,rect(0,0,w,h,'#b3c9cf') + path(`M-2 0 L6 -12 H${w-7} L${w+2} 0Z`,'#94adb8')
      + rect(9,-16,4,10,'#94adb8') + repeat(3,j=>repeat(Math.floor(h/13),k=>rect(6+j*11,5+k*12,5,7,'#94b1bb'))));
  });
  const tower = path('M0 0 V-58 L-3 -63 H2 L8 -98 L14 -63 H19 L16 -58 V0Z M8 -91 v-18','#879faa','#879faa')
    +rect(5,-54,5,14,'#d7e3e5',2);
  return city + [135,166,954,1350,1710,1740].map(x=>group(x,-13,tower)).join('')
    +repeat(66,i=>circle(i*32,-3,6+rand()*15,'#96b3b4'));
}
const art = document.querySelector('#scene');
art.innerHTML = `<defs>
 <linearGradient id="glass" x2="0" y2="1"><stop stop-color="#394d60"/><stop offset="1" stop-color="#77909b"/></linearGradient>
 <linearGradient id="sky" x2="0" y2="1"><stop stop-color="#c5e1ed"/><stop offset="1" stop-color="#f2f6ee"/></linearGradient>
 <pattern id="town" width="2160" height="180" patternUnits="userSpaceOnUse">${group(0,180,skyline())}</pattern>
 <pattern id="ties" width="32" height="9" patternUnits="userSpaceOnUse">${rect(3,0,17,9,'#758289')}</pattern>
 <pattern id="poles" width="720" height="260" patternUnits="userSpaceOnUse">
 ${rect(57,12,5,223,'#7b939e')+line('M57 18 L137 58 H57 M57 42 H-3 M89 58 V70','#728893',2)}
 </pattern></defs>
 ${rect(-600,0,2400,280,'url(#sky)')}
 <g opacity=".6"><path fill="white" d="M673 87 q10 -13 26 -10 q18 -30 51 -7 q27 -3 32 17Z M245 109 q16 -23 39 -12 q20 -33 51 -1 q15 -2 29 13Z"/></g>
 <g id="towns" opacity=".7">${rect(-600,0,4500,180,'url(#town)')}</g>
 ${rect(-600,176,2400,58,'#b5cbcb')+rect(-600,195,2400,39,'#9bb2b4')}
 <g id="masts">${rect(-600,0,3200,237,'url(#poles)')}</g>
 ${line('M-600 68 H1800 M-600 32 Q80 19 570 49 T1800 30','#637780',1.4)}
 ${rect(-600,235,2400,25,'#98a7ab')+rect(-600,235,2400,5,ink)}
 <g id="track">${rect(-600,240,2500,10,'url(#ties)')}</g>
 ${rect(-600,250,2400,6,'#748089')}
 <ellipse cx="550" cy="234" rx="363" ry="6" fill="#192d3e" opacity=".24"/>
 <g id="car1">${group(247.6,68,t3(),1.12)}</g>
 <g id="car6" style="display:none">${group(220.72,68,t6(),1.12)}</g>
 <g id="car3" style="display:none">${group(98.7,96,kt8(),.93333)}</g>`;
function drawScene(m) {
  const portrait = innerWidth < 680;
  const w = portrait ? (m.type === "kt8d5" ? 960 : 710) : 1100;
  art.setAttribute('viewBox', [550-w/2,0,w,256].join(' '));
  for (const [id,rate,period] of [['towns',5,2160],['masts',31,720],['track',36,32]]) {
    document.getElementById(id).setAttribute('transform','translate('+ (-(m.s*rate)%period) +' 0)');
  }
  document.getElementById('car1').style.display = m.type === 't3m' ? '' : 'none';
  document.getElementById('car6').style.display = m.type === 't6b5' ? '' : 'none';
  document.getElementById('car3').style.display = m.type === 'kt8d5' ? '' : 'none';
}
