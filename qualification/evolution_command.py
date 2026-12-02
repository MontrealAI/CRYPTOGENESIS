"""Exercise the local bilingual evolution console against selected source and independently pinned native seals."""
from argparse import ArgumentParser
from functools import partial
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
from urllib.parse import urlsplit

from cryptogenesis.evolution_console import EvolutionConsole, certified_network, frontier_campaign
from cryptogenesis.operator import server_for
from cryptogenesis.wallet import write_json


def exercise(source, history, pins, output, chromium=None, previous=None, prior_pins=None, campaign=None, upstream=None):
    from playwright.sync_api import expect, sync_playwright
    output.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as state:
        center = EvolutionConsole(source, Path(state)/'records', registry=partial(certified_network,history,prior_pins or pins),
                                  campaign=campaign,upstream=upstream)
        if previous or prior_pins:
            center.capture(previous or 'HEAD')
        center.registry = partial(certified_network,history,pins)
        current = center.capture()['current']
        network = current['network']
        with server_for(None,0,evolution=center) as server, sync_playwright() as browsers:
            thread = Thread(target=server.serve_forever,daemon=True)
            thread.start()
            try:
                with browsers.chromium.launch(executable_path=chromium) as browser:
                    page = browser.new_page(viewport={'width':1440,'height':1000})
                    origin = f'http://127.0.0.1:{server.server_port}'
                    errors, requests = [], []
                    page.on('pageerror',lambda error: errors.append(str(error)))
                    page.on('request',lambda request: requests.append(urlsplit(request.url).netloc))
                    page.goto(origin + '/evolution#' + center.token)
                    expect(page.locator('#metric-source')).to_have_text(current['revision'][:10],timeout=60000)
                    expect(page.locator('#metric-height')).to_have_text(str(network['pins']['height']))
                    expect(page.locator('#registry-content')).to_contain_text('consensus')
                    if urlsplit(page.url).fragment or center.token in page.content():
                        raise ValueError('session token remained visible after opening console')
                    page.screenshot(path=output/'command-center-en.png',full_page=True)
                    page.locator('[data-tab="research"]').click()
                    if upstream:
                        expect(page.locator('#upstream-panel')).to_contain_text(current['upstream']['receipt'])
                        page.screenshot(path=output/'command-center-research-en.png',full_page=True)
                    expect(page.locator('#comparison-content')).to_contain_text('exact-conventional')
                    page.locator('[data-tab="evidence"]').click()
                    page.locator('#evidence-content button').first.click()
                    expect(page.locator('#detail-content')).to_contain_text('SHA-256')
                    page.locator('#close').click()
                    page.locator('[data-tab="lineage"]').click()
                    page.locator('#replay').click()
                    expect(page.locator('#detail-content')).to_contain_text(network['pins']['root'],timeout=60000)
                    page.locator('#close').click()
                    page.locator('#language').click()
                    page.set_viewport_size({'width':390,'height':844})
                    page.locator('[data-tab="architecture"]').click()
                    expect(page.locator('h1')).to_contain_text('DEPUIS HIER')
                    if not page.evaluate('document.documentElement.scrollWidth <= innerWidth'):
                        raise ValueError('French mobile layout overflow')
                    page.screenshot(path=output/'command-center-fr-mobile.png',full_page=True)
                    if errors or set(requests) != {urlsplit(origin).netloc}:
                        raise ValueError('browser reported errors or contacted an unexpected host')
            finally:
                server.shutdown()
                thread.join()
        result = {'schema':'public.evolution.command.v1','source':current['revision'],'pins':network['pins'],
                  'constitution':network['constitution'],'certified_transitions':len(network['transitions'] or []),
                  'registry_delta':center.view()['network_delta'],'native_replay':True,'evidence_recheck':True,
                  'english_desktop':True,'french_mobile':True,'loopback_only':True,'upstream_receipt':(current.get('upstream') or {}).get('receipt')}
        write_json(output/'qualification.json',result,replace=True)
        return result


def main():
    cli = ArgumentParser(description=__doc__)
    for name in ('source','history','pins','output'):
        cli.add_argument('--'+name,required=True,type=Path)
    cli.add_argument('--previous')
    cli.add_argument('--prior-pins',type=Path)
    cli.add_argument('--chromium',help='optional installed Chromium executable')
    cli.add_argument('--upstream-state',type=Path)
    cli.add_argument('--upstream-receipt')
    cli.add_argument('--frontier',type=Path)
    cli.add_argument('--release-sha256')
    cli.add_argument('--review-sha256')
    args = cli.parse_args()
    frontier = (args.frontier,args.release_sha256,args.review_sha256)
    if any(frontier) and not all(frontier):
        cli.error('select the frontier directory, release digest and review digest together')
    selected = partial(frontier_campaign,*frontier) if all(frontier) else None
    if bool(args.upstream_state) != bool(args.upstream_receipt):
        cli.error('select upstream state and its exact receipt together')
    from .upstream_discovery import console_record
    upstream = partial(console_record,args.upstream_state,args.upstream_receipt) if args.upstream_state else None
    print(json.dumps(exercise(args.source,args.history,args.pins,args.output,args.chromium,
                              args.previous,args.prior_pins,selected,upstream),sort_keys=True))


if __name__ == '__main__':
    main()
