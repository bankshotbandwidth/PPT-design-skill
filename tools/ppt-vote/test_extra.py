"""Exercise future additions without changing the Skill, poll, or live vote data."""
from pathlib import Path
import json, shutil, tempfile, subprocess, sys
from playwright.sync_api import sync_playwright
import sync

src=sync.HERE
with tempfile.TemporaryDirectory() as tmp:
    root=Path(tmp)
    work=root/'tools/ppt-vote'
    local=root/'workspace/ppt-vote'
    local.mkdir(parents=True)
    work.mkdir(parents=True)
    for dirname in ['scripts','assets','references']:
        shutil.copytree(sync.ROOT/dirname,root/dirname,ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    shutil.copy2(sync.ROOT/'SKILL.md',root/'SKILL.md')
    for f in [*sync.STATIC,*sync.GENERATORS,'sync.py','ids.json',sync.HTML]:
        shutil.copy2(src/f,work/f)
    before=sync.read(work/'ids.json')
    (work/'votes.json').write_text('{"test":"preserve"}')
    (local/'votes.json').write_text('{"test":"preserve"}')
    media=root/'assets/curated_media'
    def insert(path,groups):
        cat=sync.read(path)
        for name in groups:
            item=cat[name][-1].copy()
            uid=item['id']+'_fixture'
            old=media/item['file']
            new=old.with_name(uid+old.suffix)
            shutil.copyfile(old,new)
            item.update(id=uid,file=new.relative_to(media).as_posix(),tag='测试素材 '+item['tag'])
            cat[name].insert(0,item)
        if 'total' in cat:cat['total']+=len(groups)
        path.write_text(json.dumps(cat,ensure_ascii=False))
    insert(media/'manifest.json',sync.CATEGORIES)
    insert(media/'marks/index.json',['marks'])
    with (root/'scripts/shared/icons.py').open('a') as f:
        f.write("""\nICON_PATHS['fixture'] = '<path d="M3 10L12 3L21 10L19 20H5Z"/>'\nICON_PATHS['fixture_alias']=ICON_PATHS['fixture']\n""")
    subprocess.run([sys.executable,str(work/'sync.py')],cwd=root,timeout=320,check=True)
    ids=sync.read(work/'ids.json')
    assert ids[:len(before)]==before and len(ids)==len(before)+6 and 'icon_fixture' in ids
    assert sync.read(work/'votes.json')=={'test':'preserve'}
    assert sync.read(local/'votes.json')=={'test':'preserve'}
    for name in [sync.HTML, 'ids.json']:
        assert (work/name).read_bytes()==(local/name).read_bytes()
    with sync_playwright() as pw:
        b=pw.chromium.launch(channel='msedge',headless=True)
        p=b.new_page()
        p.goto((work/sync.HTML).as_uri())
        p.locator('#q').fill('fixture')
        assert p.locator('article').count()==6
        for uid in ids[len(before):]:
            p.locator(f'[data-vote="{uid}"]').click()
        assert p.evaluate('total===6 && voters===1')
        p.locator('#q').fill('fixture_alias')
        assert p.locator('article').count()==1
        b.close()
    print('6 added, alias merged, existing IDs and votes preserved')
