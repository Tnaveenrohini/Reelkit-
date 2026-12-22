"""Bounded deterministic repair recipes. Never execute model-produced code."""
from pathlib import Path
import argparse
import hashlib

# This exact two-line startup guard was accepted in PR #97.
# Only restore the guard if its original unique adjacent context is present.
PATH = "public/creator.js"
HEADER = "/* Batch downloads integrate with WaveRise's existing router and UI helpers. */\n(function () {\n"
BEFORE = "  'use strict';\n  const C=window.WRCreatorCore;\n"
AFTER = ("  'use strict';\n"
         "  // The public shell handles recovery if the main application script did not load.\n"
         "  if (typeof M === 'undefined') return;\n"
         "  const C=window.WRCreatorCore;\n")

def proposal(source):
    if source.startswith(HEADER + AFTER) and source.count(AFTER) == 1 and BEFORE not in source:
        return "already-present", source
    if not source.startswith(HEADER + BEFORE) or source.count(BEFORE) != 1 or "typeof M === 'undefined'" in source:
        return "unknown-source", source
    return "repair-available", source.replace(BEFORE, AFTER, 1)

def apply(root):
    path = root / PATH
    if path.is_symlink():
        raise ValueError("Unexpected symlink")
    original = path.read_bytes().decode("utf-8")
    status, repaired = proposal(original)
    if status == "repair-available":
        path.write_bytes(repaired.encode("utf-8"))
    return status


# Exact original source fingerprint: never patch an unfamiliar admin implementation.
ADMIN_PATH = "templates/admin-bot.js"
ADMIN_SOURCE_SHA = 'e0380d848cab1c808d7f0261c18af69f16f9cdf81c2964135d13350455981ef0'
ADMIN_REPLACEMENTS = (("    const sendLinks=(m,txt)=>{const r=m.reply||'';if(!r)return [h('span',{class:'muted small'},'No reply address. Copy the text if you need it.')];\n      if(/@/.test(r))return [h('a',{class:'btn sm',href:'mailto:'+r+'?subject='+encodeURIComponent('Re: your message to WaveRise')+'&body='+encodeURIComponent(txt()),onclick:()=>mark(m)},'Send by email')];\n      let n=r.replace(/[^\\d]/g,'');if(n.length===10)n='91'+n;\n      return [h('a',{class:'btn sm',href:'https://wa.me/'+n+'?text='+encodeURIComponent(txt()),target:'_blank',rel:'noopener',onclick:()=>mark(m)},'Send on WhatsApp')]};\n    const mark=m=>{api('/api/admin/messages/'+encodeURIComponent(m.id)+'/reply',{sent:true}).then(()=>setTimeout(render,600)).catch(()=>{})};\n", "    const sendLinks=(m,txt)=>{const r=m.reply||'';if(!r)return [h('span',{class:'muted small'},'No reply address. Copy the text if you need it.')];\n      if(/@/.test(r))return [h('a',{class:'btn sm',href:'mailto:'+r+'?subject='+encodeURIComponent('Re: your message to WaveRise')+'&body='+encodeURIComponent(txt())},'Open email draft')];\n      let n=r.replace(/[^\\d]/g,'');if(n.length===10)n='91'+n;\n      return [h('a',{class:'btn sm',href:'https://wa.me/'+n+'?text='+encodeURIComponent(txt()),target:'_blank',rel:'noopener'},'Open WhatsApp draft')]};\n"), ("          ...(m.reply?[]:[mb('Mark as replied',async()=>{await save();mark(m)},'ghost sm')]));", "          ...(!m.replied?[mb('Confirm sent',async()=>{if(!confirm('Confirm that you already sent this reply outside WaveRise.'))return;await api('/api/admin/messages/'+encodeURIComponent(m.id)+'/reply',{draft:ta.value,sent:true});m.replied=true;toast('Marked sent.');render()},'ghost sm')]:[]));"), ('(edit it before sending)', '(open the draft, send it yourself, then confirm sent)'), ('Automatic publishing is restricted to the single exact previously reviewed creator-startup guard, after regression tests. New model-generated proposals remain review-only.', 'Automatic publishing is limited to reviewed exact source repairs (creator startup and reply confirmation), after regression tests. New model-generated proposals remain review-only.'), ('Reviewed creator guard already present; nothing to auto-publish.', 'Reviewed creator guard already present. Wavi checks reviewed repair recipes separately.'))

def admin_proposal(source):
    if all(source.count(after) == 1 and before not in source
           for before, after in ADMIN_REPLACEMENTS):
        return "already-present", source
    if (hashlib.sha256(source.encode("utf-8")).hexdigest() != ADMIN_SOURCE_SHA
            or any(source.count(before) != 1 for before, _ in ADMIN_REPLACEMENTS)):
        return "unknown-source", source
    updated = source
    for before, after in ADMIN_REPLACEMENTS:
        updated = updated.replace(before, after, 1)
    return "repair-available", updated

# Firefox reader/extension contexts can expose an inaccessible event target.
# Ignore only inaccessible/non-element targets, not unrelated handler failures.
BROWSER_PATH = "templates/index.html"
BROWSER_SOURCE_SHA = "7505b84a8c5f0e7f928b9daf4f656a2ab4ca22a7a6cd3e7f7244078c4cfe3fee"
LOOKUP = "const eventTargetClosest=(event,selector)=>{try{const target=event.target;return typeof target?.closest==='function'?target.closest(selector):null}catch(err){if(err?.name==='SecurityError'||/permission denied|cross-origin|insecure/i.test(String(err?.message||'')))return null;throw err}};"
BROWSER_REPLACEMENTS = (
    ("const closeAll=()=>", LOOKUP+"\nconst closeAll=()=>"),
    ("e.target.closest&&e.target.closest(", "eventTargetClosest(e,"),
    ("e.target.closest(", "eventTargetClosest(e,"),
)
def browser_proposal(source):
    if source.count(LOOKUP)==1 and "e.target.closest" not in source:
        return "already-present", source
    if (hashlib.sha256(source.encode("utf-8")).hexdigest()!=BROWSER_SOURCE_SHA
            or source.count(BROWSER_REPLACEMENTS[0][0])!=1
            or source.count(BROWSER_REPLACEMENTS[1][0])!=2
            or source.count(BROWSER_REPLACEMENTS[2][0])!=7):
        return "unknown-source", source
    updated=source
    for before,after in BROWSER_REPLACEMENTS:
        updated=updated.replace(before,after)
    # The photo-size "another" action must also tolerate a missing target.
    updated=updated.replace("eventTargetClosest(e,'.qr').remove()", "eventTargetClosest(e,'.qr')?.remove()")
    return "repair-available",updated

RECIPES = {PATH: proposal, ADMIN_PATH: admin_proposal, BROWSER_PATH: browser_proposal}

def apply_all(root, check=False):
    states = {}
    root = root.resolve()
    for name, recipe in RECIPES.items():
        path = root / name
        if path.resolve() != path or not path.is_file():
            states[name] = "unknown-source"
            continue
        source = path.read_bytes().decode("utf-8")
        state, updated = recipe(source)
        if state == "repair-available" and not check:
            path.write_bytes(updated.encode("utf-8"))
        states[name] = state
    return states


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    states = apply_all(args.root, check=args.check)
    for name, status in states.items():
        print(f"{name}: {status}", file=__import__("sys").stderr)
    print("repair-available" if "repair-available" in states.values() else
          "unknown-source" if "unknown-source" in states.values() else "already-present")
