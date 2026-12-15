from client import browser
import sys
with browser() as (page,version):
    page.goto(page.url+"operators.html")
    page.set_viewport_size({"width":390,"height":844})
    page.get_by_text("Join in browser").wait_for()
    page.locator("#lang").click()
    page.get_by_text("Rejoindre dans le navigateur").wait_for()
    page.locator("#archive").set_input_files(sys.argv[1])
    page.get_by_text("Historique vérifié",exact=False).wait_for(timeout=120000)
    print(version,page.locator("#receipt").inner_text())
    if page.evaluate("document.body.scrollWidth>innerWidth"):
        raise ValueError("Layout overflow")
