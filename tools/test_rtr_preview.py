# SPDX-License-Identifier: AGPL-3.0-or-later
"""Review Karel's converted vehicles in Chromium and, with data, in line 17 traffic (#864)."""
import argparse
import base64
import faulthandler
from pathlib import Path
import sys
import threading

from playwright.sync_api import sync_playwright

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gpu  # noqa: E402
import rtr_preview  # noqa: E402

FLEET = """async () => {
  const T = await import('three');
  const { Cars, CAR_FILES, loadCars } = await import('/src/cars.js');
  const { carTypeOf, prototypes } = await import('/src/carTypes.js');
  const { makeCar, fitCar } = await import('/src/models.js');
  const scene = new T.Scene(), camera = new T.PerspectiveCamera(), view = { cars: new Map() };
  const cars = new Cars(scene, await loadCars(await Promise.all(CAR_FILES.map(f => fetch('/' + f)))));
  let n = 0;
  for (let i = 1; i <= 230; i++) {
    if (carTypeOf(0x50000000 + i).length > 9 || carTypeOf(0x40000000 + i).length > 9)
      throw Error('coach in a parked or scripted slot');
    const type = carTypeOf(i);
    if (!type.textured) continue;
    const m = makeCar(i);
    fitCar(m, type);
    m.userData.alpha = .75;
    scene.add(m);
    view.cars.set({ id: i }, m);
    n++;
  }
  cars.sync(camera, view, null);
  const renderer = new T.WebGLRenderer();
  renderer.setSize(128, 128);
  renderer.render(scene, camera);
  const calls = renderer.info.render.calls;
  const batches = [...cars.rtr.values()].flat();
  if (prototypes.length !== 8 || batches.length !== calls || cars.stats.textured !== n)
    throw Error('incorrect batch count');
  for (const t of prototypes) {
    if (!(t.track > 0 && t.track < t.width && t.wheelbase > 0 && t.wheelbase < t.length))
      throw Error('axle dimensions ' + t.id);
    const parts = cars.rtr.get(t.id);
    if (!parts.every(b => b.count >= 2 && b.geometry.attributes.instanceFade.getX(1) === .75))
      throw Error('missing instances or fade for ' + t.id);
    if (parts.some(b => b.instanceColor) !== (t.length < 5)) throw Error('paint ' + t.id);
  }
  view.cars.clear();
  cars.sync(camera, view, null);
  renderer.render(scene, camera);
  if (renderer.info.render.calls) throw Error('empty batches');
  renderer.dispose();
  return { copies: n, calls };
}"""

DRIVE = """async () => {
  const T = await import('three'), { startShift } = await import('/tools/bench/shift.js');
  window.runSeed = 1; window.headless = true; window.headlessDraw = false;
  document.getElementById('optAuto').checked = false;
  const st = document.getElementById('selStop');
  st.value = '3'; st.dispatchEvent(new Event('change'));
  const g = await startShift({timeout:90});
  g.audio.setMuted?.(true); window.freeCam = true;
  const gv = window.run.gameView, view = window.run.trafficView;
  for (let i = 0; i < 45 * 30; i++) traffic.update(1 / 30);
  gv.sync(); gv.syncCrowd(); view.sync(camera); cars.sync(camera, view, gv);
  const active = [...view.cars].filter(([c,m]) => c.pose && m.userData.alpha > .99 && m.visible);
  const origin = camera.position.clone();
  active.sort((a,b) => a[1].position.distanceTo(origin) - b[1].position.distanceTo(origin));
  const ids = [];
  for (const [c,m] of active) {
    if (!c.type.textured) continue;
    if (!m.matrixWorld.elements.every(Number.isFinite)) throw Error('invalid road pose ' + c.type.id);
    if (m.userData.type !== c.type || !m.userData.carsHidden ||
        c.half !== c.type.length / 2 || c.halfW !== c.type.width / 2) throw Error(c.type.id + ' footprint');
    const parts = cars.rtr.get(c.type.id);
    if (!parts.every(b => b.visible && b.count === parts[0].count && b.count > 0)) throw Error('missing part');
    ids.push(c.type.id);
  }
  const visible = active.filter(([c]) => c.type.textured);
  window.picture = (i, side) => {
    const [c,m] = visible[i], t = c.type;
    const dir = new T.Vector3(0,0,1).applyQuaternion(m.quaternion);
    const right = new T.Vector3(1,0,0).applyQuaternion(m.quaternion);
    const p = m.position.clone(), q = p.clone();
    q.y += t.height * .44; p.y += t.height * .88 + 1.15;
    p.addScaledVector(dir,t.length * .92).addScaledVector(right,side * t.length);
    camera.fov = 33; camera.near = .04; camera.updateProjectionMatrix();
    camera.position.copy(p); camera.lookAt(q);
    camera.updateMatrixWorld(); cars.sync(camera,view,gv); renderer.render(scene,camera);
    return renderer.domElement.toDataURL('image/jpeg',.9).split(',')[1];
  };
  return { ids, stats: cars.stats, calls: [...cars.rtr.values()].flat().filter(b => b.visible).length };
}"""


def review(page, url, pictures):
    page.goto(url + "/tools/rtr/?drive")
    for model in ["fabia", "octavia", "skoda120", "c734", "c954", "810"]:
        page.locator('[id="' + model + '"]').click()
        variants = {"810": ["-blue"], "c734": ["-red"], "c954": ["-red", "-region"]}
        for i, suffix in enumerate([""] + variants.get(model, [])):
            if i:
                page.select_option("#variant", str(i))
            page.wait_for_function("id => document.querySelector('canvas').dataset.model === id", arg=model + suffix)
            assert page.locator("#message").is_hidden()
            if pictures:
                page.screenshot(path=pictures / f"rtr-{model}{suffix}.jpg", quality=90)
        if model == "810":
            assert "Bdtax 782" in page.text_content("h1")
            page.click("#solo")
            page.wait_for_function("() => document.querySelector('h1').textContent === 'ČD 810'")
        if model not in variants:
            page.click("#compare")
            page.wait_for_function("() => document.querySelector('#detail').textContent.includes('Generated')")
            page.select_option("#variant", "2")
    print(page.evaluate(FLEET), flush=True)
    if not (rtr_preview.ROOT / "data/line17.json").exists():
        print("Skipping traffic without line 17 data")
        return
    link = page.get_attribute("#drive", "href")
    page.goto(url + link + "&seed=7")
    page.wait_for_function("() => document.getElementById('menu') && !document.getElementById('menu').classList.contains('hidden')",
                           timeout=120000)
    result = page.evaluate(DRIVE)
    print(result, flush=True)
    assert result["ids"] and result["calls"] > 0 and result["stats"]["textured"] >= len(result["ids"])
    assert page.evaluate("() => picture(0, -1) !== picture(0, 1)"), "both road views are identical"
    if pictures:
        for i, model in enumerate(result["ids"]):
            for side in (-1, 1):
                data = page.evaluate(f"picture({i},{side})")
                (pictures / f"road-{model}-{i}-{side}.jpg").write_bytes(base64.b64decode(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pictures", type=Path)
    pictures = parser.parse_args().pictures
    if not any(rtr_preview.MODELS.glob("*.glb")):
        if pictures:
            parser.error(rtr_preview.BUILD)
        print(f"Skipped preview. {rtr_preview.BUILD}")
        return
    if pictures:
        pictures.mkdir(parents=True, exist_ok=True)
    with rtr_preview.server(0) as server, sync_playwright() as pw:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        browser = gpu.launch(pw)[0]
        try:
            page = browser.new_page(viewport={"width": 1140, "height": 660})
            errors = []
            page.on("pageerror", lambda e: errors.append(str(e)))
            page.on("console", lambda m: errors.append(m.text[:400]) if "Shader Error" in m.text else None)
            review(page, f"http://127.0.0.1:{server.server_port}", pictures)
            assert not errors, errors
        finally:
            browser.close()
            server.shutdown()


if __name__ == "__main__":
    faulthandler.dump_traceback_later(240, exit=True)
    main()
    faulthandler.cancel_dump_traceback_later()
