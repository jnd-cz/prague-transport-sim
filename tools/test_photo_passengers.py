# SPDX-License-Identifier: AGPL-3.0-or-later
"""Board and empty each photo T3 with the game controller, and draw its occupied saloon in Chromium."""
import faulthandler
import functools
import hashlib
import http.server
import json
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

CHECK = """async (car) => {
  const {createConsist} = await import('/src/passengers/consist.js');
  const {rng} = await import('/src/random.js');
  const {excludedFromPassengers} = await import('/src/passengers/saloon-space.js');
  const T = await import('three');
  const layout = await (await fetch('/assets/passengers/t3-'+car+'-saloon.json')).json();
  const {model,pose} = t3studio;
  pose(model,{doors:1});
  const floor = model.getObjectByName('Interior_Floor'), ray = new T.Raycaster();
  const cushions=[];
  model.getObjectByName('Interior').traverse(o => {
    if (/^(Red_seat_cushion|.*_moulded_seat)$/.test(o.material?.name)) cushions.push(o);
  });
  for (const {id,anchor} of layout.seats) {
    ray.set(new T.Vector3(-anchor.z,3,anchor.x),new T.Vector3(0,-1,0));
    const surface=ray.intersectObjects(cushions,false)[0];
    if (!surface || Math.abs(surface.point.y-anchor.y)>.003) throw Error('Seat misses cushion: '+id);
  }
  function deck(x,z) {
    ray.set(new T.Vector3(-z,2.1,x),new T.Vector3(0,-1,0));
    return ray.intersectObject(floor,false)[0]?.point.y;
  }
  for(const place of layout.standing.places) {
    if(Math.abs(deck(place.x,place.z)-layout.floorY)>.003 || !Number.isFinite(deck(place.x,place.z))
       || excludedFromPassengers(layout,place.x,place.z)) throw Error('Standing off the deck: '+place.id);
  }
  for(const [i,d] of layout.doors.entries()) for(const dx of d.laneOffsets) {
    for(const level of d.entryLevels) {
      if(!(Math.abs(deck(d.x+dx,level.footZ)-level.y)<.003)) throw Error('Unsupported foot at '+d.id);
    }
    for(let cm=-22;cm<=22;cm++) for(const y of [1.25,1.65,2.1]) {
      ray.set(new T.Vector3(-1.5,y,d.x+dx+cm/100),new T.Vector3(1,0,0));
      if(ray.intersectObject(model.rig.doors[i].node,true).length) throw Error('Door intersects '+d.id+' lane at '+dx);
    }
  }
  const results=[];
  for(const frontOnly of [false,true]) {
    const pax=createConsist(layout,{cars:1,crush:layout.capacity.shown,rand:rng(1256)});
    const n=frontOnly?12:pax.shown, lanes={in:new Set(),out:new Set()};
    if(frontOnly) pax.onlyDoor('Front');
    const open=frontOnly?[{Front:true}]:true;
    pax.board(n,0);
    for(let i=0;i<6000;i++){
      for(const x of pax.update(.05,open)) lanes[x.dir].add(x.lane);
      if(pax.aboard===n && !pax.cars[0].c.snapshot().moving) break;
    }
    if(pax.aboard!==n || pax.cars[0].c.snapshot().moving) throw Error('Boarding did not settle');
    const problems=pax.check();
    if(problems.length) throw Error(problems.join(', '));
    if(pax.alight(n)!==n) throw Error('Alighting count');
    for(let i=0;i<6000 && pax.cars[0].c.actors.size;i++)
      for(const x of pax.update(.05,open)) lanes[x.dir].add(x.lane);
    if(pax.aboard || pax.cars[0].c.actors.size || pax.check().length) throw Error('Car did not empty');
    for(const used of Object.values(lanes)) if(used.size!==(frontOnly?2:6)) throw Error('Missing stream '+[...used]);
    results.push({passengers:n,streams:[...lanes.in].sort()});
  }
  return results;
}"""


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    faulthandler.dump_traceback_later(240, exit=True)
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=ROOT)) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                for car in ("6312", "6892"):
                    raw = (ROOT / f"assets/t3photo/tatra-t3-{car}.glb").read_bytes()
                    layout = json.loads((ROOT / f"assets/passengers/t3-{car}-saloon.json").read_text())
                    assert layout["assetSha256"] == hashlib.sha256(raw).hexdigest()
                    page = browser.new_page(viewport={"width": 1120, "height": 700})
                    errors = []
                    page.on("pageerror", errors.append)
                    page.goto(f"http://127.0.0.1:{server.server_port}/tools/t3-model/?car={car}")
                    page.wait_for_function("() => window.t3studio")
                    print(car, page.evaluate(CHECK, car), flush=True)
                    page.get_by_role("button", name="Interior", exact=True).click()
                    for mode, count in (("seats", 24), ("full", layout["capacity"]["shown"])):
                        if mode == "full":
                            page.get_by_role("button", name="Floor plan", exact=True).click()
                            page.evaluate("t3studio.camera.clearViewOffset()")
                        page.select_option("#passengers", mode)
                        page.wait_for_function("(n) => document.querySelector('#aboard').textContent === n+' aboard'", arg=count)
                        drawn = page.evaluate("""() => {
                          const frame=t3studio.scene.getObjectByName('Passenger_frame');
                          return frame.children.reduce((total,child) =>
                            total+(child.visible ? (child.isInstancedMesh ? child.count : 1) : 0),0);
                        }""")
                        assert drawn == count, (car, mode, drawn, count)
                        out = ROOT / "reports" / f"photo-passengers-{car}-{mode}.jpg"
                        page.locator("canvas").first.screenshot(path=str(out), type="jpeg", quality=90,
                                style="aside,header,footer,.status {visibility:hidden}")
                    assert not errors, errors
                    page.close()
                browser.close()
        finally:
            server.shutdown()
    faulthandler.cancel_dump_traceback_later()


if __name__ == "__main__":
    main()
