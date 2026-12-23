"""WaveRise Guides: original step-by-step articles, rendered on the server (wr_seo) inside the normal page.
Each guide: slug, category, title, description, read time, the tool it explains, sections of HTML (our own writing)."""
import html as _html
from datetime import date

esc = lambda v: _html.escape(str(v), quote=True)
UPDATED = "2026-11-02"
UPDATED_TXT = "2 November 2026"
AUTHOR = "WaveRise Team"

CATS = [("forms", "Exam & job forms"), ("photos", "Photos"), ("whatsapp", "WhatsApp"), ("video", "Video & Reels"), ("festivals", "Festivals")]
CAT_NAME = dict(CATS)
ICONS = {
    "video": '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m10 9 5 3-5 3z"/>',
    "forms": '<rect x="5" y="3" width="14" height="18" rx="2"/><circle cx="12" cy="10" r="2.6"/><path d="M8 18c.8-2 2.2-3 4-3s3.2 1 4 3"/>',
    "sign": '<path d="M4 17c3-1 4-4 6-4s3 3 6 3 3-2 4-3"/><path d="M4 7h16"/>',
    "photos": '<rect x="3" y="5" width="18" height="14" rx="2"/><circle cx="9" cy="10" r="2"/><path d="M21 16l-5-5-8 8"/>',
    "whatsapp": '<rect x="4" y="5" width="16" height="12" rx="2"/><path d="M9 21h6M12 17v4"/>',
    "festivals": '<path d="M12 3c2 3 3 5 3 7a3 3 0 0 1-6 0c0-2 1-4 3-7z"/><path d="M6 21h12M8 17h8"/>',
}

GUIDES = [
    {
        "slug": "animate-a-reel-title-on-android", "cat": "video", "icon": "video", "read": 4,
        "tool": ("Motion Studio", "/motion-studio"),
        "title": "Make a Five-Second Reel Title on Android",
        "desc": "Try a five-second vertical project with two text keyframes, then check the finished title against Reel overlays.",
        "lead": "Start with one short title, not a pile of effects. Follow this five-second example to move a line of text into place, give people time to read it, and check that the Reel buttons won’t cover it.",
        "_updated": "2026-12-19", "_published": "2026-12-19",
        "sections": [
            ("setup", "Set up a five-second canvas",
             '<p>Open <a href="/motion-studio">Motion Studio</a> and choose <b>Load sample</b> if you want to see a finished example first. '
             'For your own version, choose <b>New project</b>, set <b>Frame</b> to <b>9:16</b> and <b>Length</b> to <b>5 s</b>. '
             'Tap <b>+ Text</b>. On a narrow phone, scroll down from the preview to the layers and inspector. Use a title that fits on one line, such as <b>My morning ride</b>. '
             'Set the text layer’s <b>End s</b> to 5 if it doesn’t already reach the end.</p>'),
            ("keys", "Make the title rise, then hold it",
             '<ol><li>Move the playhead to <b>0.00 s</b>. Set <b>X</b> to <b>50</b>, <b>Y</b> to <b>72</b> and <b>Opacity %</b> to <b>0</b>. '
             'Tap <b>Set keyframe</b>.</li><li>Move the playhead to about <b>0.80 s</b>. With the same text layer selected, leave X at 50, set Y to <b>58</b> '
             'and opacity to <b>100</b>. Choose <b>Smooth</b> easing and set the second keyframe.</li><li>Tap <b>Play</b>. '
             'The line should rise as it fades in, then stay still. If it stays invisible, check that the second keyframe is on the same layer and has opacity 100.</li></ol>'),
            ("readability", "Check legibility on the smallest screen",
             '<p>Keep the longest word away from the right edge. If the title looks cramped, shorten it before making the font smaller. '
             'For footage that alternates between light and dark, add a shape behind the text on a lower layer or switch to a frame with more consistent contrast. '
             'Pause on the brightest frame and again when the title stops moving. If a word disappears in either, fix the contrast before export.</p>'),
            ("export", "Export and check where the Reel controls go",
             '<p>Use <b>Export</b> and keep the browser tab open during export. If your browser outputs WebM rather than MP4, check whether your posting app '
             'accepts it before committing to the final edit. Open the saved clip in <a href="/reel-safe-zone">Reel Safe Zone</a> and scrub to the title’s widest frame. '
             'If the text touches the guide markings, return to Motion Studio and move it inward. The safe-zone marks are planning guides, not guaranteed Instagram dimensions.</p>'),
        ],
        "related": ["check-reel-caption-placement", "make-ringtone-from-video-android"],
    },
    {
        "slug": "check-reel-caption-placement", "cat": "video", "icon": "video", "read": 4,
        "tool": ("Reel Safe Zone", "/reel-safe-zone"),
        "title": "Check Reel Caption Placement Before Posting",
        "desc": "Check a vertical video with a three-frame review, then move captions away from bottom controls and right-hand buttons.",
        "lead": "A caption can look centred in your editor and still run underneath the buttons in a Reel. Use this three-frame check to catch the first, widest and lowest caption positions before you post.",
        "_updated": "2026-12-19", "_published": "2026-12-19",
        "sections": [
            ("sample", "See what the controls can cover",
             '<p>Open <a href="/reel-safe-zone">Reel Safe Zone</a> and tap <b>Use sample</b>. The tinted edges mark where you should avoid placing important text. '
             'Try the sample caption at <b>80%</b> vertical position, then move it back to <b>58%</b>. At 80% its centre is below the default lower boundary (76% from the top). '
             'At 58% it has more room. The whole caption needs to fit, not just its centre.</p>'
             '<figure><img src="/reel-caption-layout.svg" width="640" height="400" alt="Two vertical frames: a caption at 80 percent overlaps the tinted bottom area; a caption at 58 percent sits within the guide." loading="lazy" style="width:100%;height:auto;border-radius:16px"><figcaption>Default WaveRise guides in an illustrative preview. Platform layouts vary.</figcaption></figure>'),
            ("three-frames", "Check three moments in your own clip",
             '<ol><li><b>First appearance:</b> pause when the text enters. A slide-in can briefly take a word into the right-hand controls even if it ends in the centre.</li>'
             '<li><b>Widest line:</b> scrub to the most characters on screen. If it crosses a side guide, split it into two short lines or move the text left.</li>'
             '<li><b>Lowest line:</b> pause on any subtitle or end card near the bottom. Raise it if the guide touches it, then check that it isn’t covering someone’s face.</li></ol>'
             '<p>Choose a video from your device to preview it. The checker doesn’t rewrite your video or move baked-in text. Make those changes in your editor and check the new export.</p>'),
            ("options", "Keep room for the real interface",
             '<p>The default top, bottom, left and right margins are adjustable. If your posting account shows a longer description or different controls, leave more '
             'space rather than assuming these margins are fixed. Try the platform’s own draft preview before posting. Check again with the sound off: '
             'a viewer should still be able to read the first line without pausing.</p>'),
        ],
        "related": ["animate-a-reel-title-on-android", "long-video-whatsapp-status"],
    },
    {'slug': 'make-ringtone-from-video-android',
     'cat': 'whatsapp',
     'icon': 'whatsapp',
     'read': 4,
     'tool': ('Reel to Ringtone', '/reel-to-ringtone'),
     'title': 'Make a Ringtone From a Video on Android',
     'desc': 'Turn a video you recorded into an MP3 ringtone on Android. Trim the part you want, preview it, '
             'download it, and set it as your call sound.',
     'lead': 'You don’t need to upload a video or paste a social media link to make a ringtone. If the clip is '
             'already on your Android phone and you own the audio or have permission to use it, WaveRise can '
             'trim the sound in your browser and save it as an MP3. Then you can set that MP3 as your call '
             'ringtone.',
     'sections': [('pick-a-file',
                   'Start with a video you already have',
                   '<p>Pick a recording with a clear sound: your own tune, a voice recording with everyone’s '
                   'permission, or a short clip of something you recorded yourself. Play it once in your '
                   'gallery so you know roughly where the useful sound begins. A clip with a few seconds of '
                   'silence before the good part still works: you’ll skip that silence with the start slider. '
                   'If all you have is a social media link, this guide doesn’t use it. You need an actual file '
                   'saved on your phone.</p>'),
                  ('open-the-tool',
                   'Open the local file option',
                   '<p>Open WaveRise’s <a href="/reel-to-ringtone">Reel to Ringtone tool</a> in your Android '
                   'browser. Skip the link box and find the card that says “Or make a ringtone from your own '
                   'video or song.” Tap “Choose video or song” and select your recording from the Android file '
                   'picker. The tool reads the audio in the browser instead of uploading your file. If you '
                   'already have a sound file instead of a video, you can pick that file using the same '
                   'button.</p>'),
                  ('trim-and-preview',
                   'Choose a short section and listen to it',
                   '<p>Under Length, pick 20, 30 or 40 seconds. Move “Where it starts” to the point just before '
                   'the sound you want. The timestamps below the slider show what will be kept. Tap “Play this '
                   'part” and listen for words clipped at the beginning or an awkward silence at the end. If '
                   'the recording ends before the selected length, the export stops when the recording stops. '
                   'For a sharp ending, leave “Fade out at the end” checked to soften it. If you want the last '
                   'note or word to stay clear, turn the fade off and preview your selection again.</p>'),
                  ('download-mp3',
                   'Make and download the MP3',
                   '<p>Tap “Make ringtone.” When the result appears, tap “Download ringtone.” Look in your '
                   'browser’s Downloads or the Downloads folder in your file manager for a name ending in '
                   '-ringtone.mp3. Play the downloaded file before changing any settings. A clip that sounds '
                   'fine in headphones may be too quiet on the phone speaker, so give it one listen at an '
                   'ordinary ring volume. If you export another take, check the filename or download time '
                   'before choosing which one to keep.</p>'),
                  ('set-android-ringtone',
                   'Set it as your call ringtone',
                   '<p>One route is Files by Google: open Audio, find and play the MP3, then use More → Set as '
                   'ringtone. If Android prompts for permission to modify system settings, only grant it to the '
                   'file manager if you’re comfortable. Another route is Settings → Sound &amp; vibration → '
                   'Ringtone. Select your audio file if the picker offers it and save. Menu names vary by '
                   'phone; search Settings for “ringtone” if you don’t see that path. If the picker still '
                   'doesn’t list the MP3, copy it into the Ringtones folder and reopen the picker. On a '
                   'dual-SIM phone, check which SIM you changed if your phone shows two ringtone settings.</p>'),
                  ('troubleshooting',
                   'If the file will not open or your phone stays silent',
                   '<p>Start by playing the original recording. A silent video can’t produce a ringtone, and '
                   'some files use audio the browser can’t read. Try a short MP4 recorded by your phone or a '
                   'standard MP3 if you get a read error. If the MP3 downloaded but the phone doesn’t ring, '
                   'check ringtone volume, silent mode and Do Not Disturb. Make a test call from another phone '
                   'to hear what a real call sounds like. Keep your ringtone local unless you made the audio '
                   'yourself or have permission to share it; making an MP3 does not give you the right to '
                   'upload someone else’s music.</p><p>Android references: <a '
                   'href="https://support.google.com/files/answer/10018943">Set a ringtone in Files by '
                   'Google</a> and <a href="https://support.google.com/android/answer/9082609">Change Android '
                   'sound settings</a>.</p>')],
     'related': ['adobe-premiere-android-export-9-16-reel', 'long-video-whatsapp-status'],
     '_updated': '2026-12-05'},

    {"slug": "resize-photo-20-50-kb-exam-forms", "cat": "forms", "icon": "forms", "read": 4, "tool": ("Photo MB to KB", "/photo-mb-to-kb"),
     "title": "How to resize a photo to 20–50 KB for exam forms",
     "desc": "Make your photo the size an online exam or job form asks for, on your phone, without losing a clear face. Free, no upload.",
     "lead": "Most online application forms reject photos that are too big. A phone photo is usually 2 to 5 MB, while many forms want 20 to 50 KB. Here is how to make your photo fit, on your phone, without losing a clear face.",
     "sections": [
         ("what", "1. What the form asks for",
          "<p>Every notification lists the photo rules. Before you start, write down three things:</p>"
          "<ul><li><b>File size</b>, for example “between 20 KB and 50 KB”.</li><li><b>File type</b>, usually JPG or JPEG.</li>"
          "<li><b>Pixels</b>, only if the form gives them, for example 200 × 230 px.</li></ul>"
          "<p>Many forms ask for a JPG photo between 20 and 50 KB, and a signature between 10 and 20 KB. These are only examples: the notification for your exam is always the rule to follow.</p>"),
         ("steps", "2. Step by step",
          "<ol><li>Open <a href=\"/photo-mb-to-kb\">Photo MB to KB</a> and tap <b>Choose photo</b>.</li>"
          "<li>Tap the size the form asks for, such as <b>Under 50 KB</b>. For any other size, tap <b>Type my own</b>.</li>"
          "<li>If the form gives a smallest size too, type it in <b>Smallest size</b>. If it gives exact pixels, type the width and height.</li>"
          "<li>Tap <b>Download</b> and upload the new file to your form.</li></ol>"
          "<p>WaveRise keeps the clearest picture that fits the size. The photo is made on your phone and is never uploaded to our server.</p>"),
         ("rejects", "3. If the form still rejects it",
          "<ul><li><b>Wrong type:</b> most forms want JPG. Photo MB to KB always saves a JPG.</li>"
          "<li><b>“File too small”:</b> the form has a minimum size. Type it in Smallest size and WaveRise fills the file up to it without changing the picture.</li>"
          "<li><b>Wrong dimensions:</b> type the exact width and height from the notification.</li>"
          "<li><b>Face not clear:</b> start from a well-lit photo taken against a plain wall. A sharper start gives a sharper result.</li></ul>"),
         ("tips", "4. Tips for a photo that passes",
          "<p>Use a recent photo with a plain light background, your face straight to the camera and both ears visible if the rules ask for it. Avoid filters and heavy edits. If the form also needs your name and the date under the photo, use <a href=\"/photo-with-name-and-date\">Photo with Name &amp; Date</a>.</p>"),
     ], "related": ["clean-signature-online-application", "passport-photo-size-print"]},

    {"slug": "clean-signature-online-application", "cat": "forms", "icon": "sign", "read": 3, "tool": ("Signature Maker", "/signature-resizer"),
     "title": "Make a clean signature for online applications",
     "desc": "Turn a phone photo of your signature into a clean, white-background image at the exact pixels and KB a form asks for.",
     "lead": "Bank, exam and job portals often ask for a scanned signature in a strict size. You don’t need a scanner: a phone photo and a few taps are enough.",
     "sections": [
         ("paper", "1. Sign on plain paper",
          "<p>Use plain white paper and a black or dark blue pen. Sign a little bigger than usual, in the middle of the page, and leave space around it. Avoid lined or coloured paper: the lines can show up in the final image.</p>"),
         ("photo", "2. Take a good photo",
          "<p>Hold your phone straight above the paper in good daylight. Make sure your hand or phone doesn’t throw a shadow across the signature, and that the whole signature is in focus.</p>"),
         ("make", "3. Make it the right size",
          "<ol><li>Open <a href=\"/signature-resizer\">Signature Maker</a> and choose your photo.</li>"
          "<li>Pick the size your form asks for. Bank exam forms often ask for 140 × 60 px and 10–20 KB; always check your notification.</li>"
          "<li>Choose black or blue ink and move the ink darkness slider if lines look thin.</li>"
          "<li>Download the signature and upload it to the form.</li></ol>"
          "<p>WaveRise makes the paper pure white, darkens the ink and crops the signature neatly. It all happens on your phone.</p>"),
         ("problems", "4. Common problems",
          "<ul><li><b>Grey background:</b> retake the photo in brighter light.</li><li><b>Broken lines:</b> move the ink darkness slider to the right.</li>"
          "<li><b>File too big or small:</b> choose <b>My own size</b> and type the pixels and KB range from the notification.</li></ul>"),
     ], "related": ["resize-photo-20-50-kb-exam-forms", "passport-photo-size-print"]},

    {"slug": "long-video-whatsapp-status", "cat": "whatsapp", "icon": "whatsapp", "read": 3, "tool": ("Status Splitter", "/whatsapp-status-splitter"),
     "title": "Post a long video on WhatsApp Status",
     "desc": "WhatsApp Status only takes short clips. Here is how to share a longer video in parts, in the right order.",
     "lead": "WhatsApp Status only accepts short video clips, so a longer video gets cut off. The fix is to split it into parts and post them one after another, so your contacts see the whole video in order.",
     "sections": [
         ("limit", "1. Why your video gets cut",
          "<p>Each Status clip has a time limit. Recent versions of WhatsApp allow up to about a minute, older versions less. Anything longer is trimmed, so the end of your video is lost.</p>"),
         ("own", "2. A video on your phone",
          "<p>When you add a long video from your gallery, WhatsApp shows a trimmer at the top. Post the first part, then add the same video again and choose the next part. It works, but it is slow for long videos.</p>"),
         ("split", "3. A public video with a link",
          "<ol><li>Copy the link of the public video.</li><li>Open <a href=\"/whatsapp-status-splitter\">Status Splitter</a>, paste the link and choose 15, 30 or 60-second parts.</li>"
          "<li>Tap <b>Send to WhatsApp</b> on part 1, then part 2, and so on, so they appear in order.</li></ol>"
          "<p>Only share videos you made or have permission to share.</p>"),
         ("small", "4. Make it quicker to send",
          "<p>Big files are slow on mobile data. <a href=\"/compress-video-for-whatsapp\">Make it small</a> makes a lighter MP4 that still looks good on a phone screen.</p>"),
     ], "related": ["resize-photo-20-50-kb-exam-forms", "diwali-greeting-own-photo"]},

    {"slug": "passport-photo-size-print", "cat": "photos", "icon": "photos", "read": 5, "tool": ("Passport Photo", "/passport-photo-maker"),
     "title": "Passport photo sizes and how to print them",
     "desc": "The common passport and visa photo sizes, how to make one at home with a white background, and how to print a full sheet cheaply.",
     "lead": "A studio isn’t the only way to get passport photos. With a good phone photo you can make the right size at home and print a whole sheet at any photo shop for a few rupees.",
     "sections": [
         ("sizes", "1. Common sizes",
          "<ul><li><b>35 × 45 mm</b>: used by many passport and visa applications, including India’s.</li>"
          "<li><b>2 × 2 inches (51 × 51 mm)</b>: used for US visas and passports.</li><li><b>Stamp size</b>: some local forms ask for a smaller photo.</li></ul>"
          "<p>Rules change and every office has its own, so always check the current photo rules for your application before printing.</p>"),
         ("take", "2. Take the photo",
          "<p>Stand in front of a plain light wall in daylight. Look straight at the camera with a neutral face, eyes open and hair away from your face. Ask someone to take the photo from about one metre away at eye level.</p>"),
         ("make", "3. Make it the right size",
          "<ol><li>Open <a href=\"/passport-photo-maker\">Passport Photo</a> and choose your photo.</li>"
          "<li>Pick the size. WaveRise finds your face, centres it and makes the background white.</li>"
          "<li>Download a single photo for online forms, or a print sheet.</li></ol>"),
         ("print", "4. Print a sheet",
          "<p>A 4 × 6 inch print holds 8 photos of 35 × 45 mm, and an A4 page about 30, both at 300 dpi. Ask the photo shop for a normal 4 × 6 print at actual size, with no cropping or “fit to page”, then cut along the lines.</p>"),
     ], "related": ["remove-photo-background-profile-picture", "resize-photo-20-50-kb-exam-forms"]},

    {"slug": "diwali-greeting-own-photo", "cat": "festivals", "icon": "festivals", "read": 2, "tool": ("Festival Frames", "/festival-frames"),
     "title": "Make a Diwali greeting with your own photo",
     "desc": "Send a personal Diwali wish with your own photo and name, ready for WhatsApp Status or a post. Free and made on your phone.",
     "lead": "Forwarded greetings all look the same. A greeting with your own photo and name feels personal, and it takes less than a minute.",
     "sections": [
         ("photo", "1. Pick a good photo",
          "<p>Choose a clear photo of yourself or your family, with faces well lit. Photos taken in daylight or near a lamp work best. A plain background makes the frame stand out.</p>"),
         ("make", "2. Make the greeting",
          "<ol><li>Open <a href=\"/festival-frames\">Festival Frames</a> and choose <b>Diwali</b>.</li>"
          "<li>Add your photo and type your name or your family’s name.</li><li>Pick Status or post size.</li>"
          "<li>Tap <b>Send to WhatsApp</b> or download the image.</li></ol>"),
         ("more", "3. Other festivals",
          "<p>The same tool has frames for Pongal and Sankranti, Holi, Eid, Onam, Ganesh Chaturthi, Christmas, New Year, birthdays and more. For a fresh good-morning image every day, try <a href=\"/daily-status-images\">Daily Status</a>.</p>"),
         ("cutout", "4. Want only the person?",
          "<p>Use <a href=\"/background-remover\">Background Remover</a> first to cut yourself out of a busy photo, then add the cut-out to the frame.</p>"),
     ], "related": ["remove-photo-background-profile-picture", "long-video-whatsapp-status"]},

    {"slug": "remove-photo-background-profile-picture", "cat": "photos", "icon": "photos", "read": 3, "tool": ("Background Remover", "/background-remover"),
     "title": "Remove a photo background for a profile picture",
     "desc": "Cut yourself out of any photo and put a clean white, coloured or blurred background behind you. The AI runs on your phone.",
     "lead": "A clean background makes a profile picture look professional. You can remove the background of any photo in a few seconds, without uploading it anywhere.",
     "sections": [
         ("choose", "1. Choose the right photo",
          "<p>The AI looks for a person. It works best when your face and shoulders are clear, in focus and not covered by other people or objects.</p>"),
         ("remove", "2. Remove the background",
          "<ol><li>Open <a href=\"/background-remover\">Background Remover</a> and tap <b>Choose photo</b>.</li>"
          "<li>The first time, your browser downloads the AI once. After that it is faster.</li>"
          "<li>Pick a background: transparent, white, a colour of your choice or a blurred version of the original.</li><li>Download the picture.</li></ol>"),
         ("where", "3. Where to use it",
          "<ul><li><b>WhatsApp, LinkedIn and email:</b> white or a soft colour looks professional.</li>"
          "<li><b>Forms:</b> many need a white background. <a href=\"/passport-photo-maker\">Passport Photo</a> also sets the exact size.</li>"
          "<li><b>Stickers:</b> <a href=\"/whatsapp-sticker-maker\">Sticker Maker</a> turns the cut-out into a WhatsApp sticker.</li></ul>"),
         ("privacy", "4. Your photo stays private",
          "<p>The AI runs inside your browser, so your photo is never uploaded to WaveRise.</p>"),
     ], "related": ["passport-photo-size-print", "diwali-greeting-own-photo"]},
]
from wr_guides_batch import GUIDES as BATCH_GUIDES

GUIDES += BATCH_GUIDES
BY_SLUG = {g["slug"]: g for g in GUIDES}
HOME_PICKS = ["animate-a-reel-title-on-android", "resize-photo-20-50-kb-exam-forms", "check-reel-caption-placement"]


def list_guides():
    from wr_store import STORE, StoreError
    import wr_manage as MG
    guides = dict(BY_SLUG)
    try:
        saved = STORE.cached("managed_guides", lambda: STORE.hall("managed_guides"), ttl=5) if STORE.ok else {}
    except StoreError:
        saved = {}
    for slug, version in saved.items():
        if version.get("hidden"):
            guides.pop(slug, None)
        elif version.get("live"):
            guides[slug] = MG.guide_public(version["live"])
            if slug in BY_SLUG and BY_SLUG[slug].get("thumbnail"):
                guides[slug].update({key: BY_SLUG[slug][key] for key in ("thumbnail", "thumbnail_alt")})
    return list(guides.values())


def get_guide(slug):
    return next((g for g in list_guides() if g["slug"] == slug), None)


def icon(name, size=26):
    return (f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{ICONS.get(name, ICONS["photos"])}</svg>')


AD = '<div class="adanchor" data-ad="guide"></div>'


def article_language(g):
    # Managed articles currently use English or Telugu; site chrome can follow
    # the visitor's preference independently of the article.
    lead = g.get("lead", "")
    return "te" if sum("\u0c00" <= ch <= "\u0c7f" for ch in lead) >= 8 else "en"


def thumbnail_html(g, article=False):
    if not g.get("thumbnail"):
        return ""
    alt = g.get("thumbnail_alt", "") if article else ""
    style = ("display:block;width:100%;height:auto;border-radius:16px;margin:14px 0" if article
             else "display:block;width:100%;height:auto;aspect-ratio:16/9;object-fit:contain")
    return (f'<img src="{esc(g["thumbnail"])}" width="1200" height="675" '
            f'alt="{esc(alt)}" loading="lazy" decoding="async" style="{style}">')


def article_html(g):
    available = {guide["slug"]: guide for guide in list_guides()}
    updated = g.get("_updated", UPDATED)
    updated_text = str(date.fromisoformat(updated).day) + date.fromisoformat(updated).strftime(" %B %Y")
    toc = "".join(f'<li><a href="#{esc(i)}">{esc(t)}</a></li>' for i, t, _ in g["sections"])
    body = []
    for n, (i, t, h) in enumerate(g["sections"]):
        body.append(f'<h2 id="{esc(i)}" tabindex="-1">{esc(t)}</h2>{h}')
        if n == 0:
            body.append(AD)
        if n == 1:
            body.append(f'<div class="gcta"><span>Ready to try it? It takes about a minute.</span><a class="btn go" href="{esc(g["tool"][1])}">Open {esc(g["tool"][0])}</a></div>')
    rel = "".join(f'<a class="grel" href="/guides/{esc(s)}">{esc(available[s]["title"])}</a>' for s in g["related"] if s in available)
    return (f'<article class="page gpage" data-page="guide" lang="{article_language(g)}">'
            f'<nav class="crumb" aria-label="Breadcrumb"><a href="/guides">Guides</a> › <a href="/guides?topic={esc(g["cat"])}">{esc(CAT_NAME[g["cat"]])}</a></nav>'
            f'<h1>{esc(g["title"])}</h1>'
            f'<div class="byline"><span class="bav" aria-hidden="true"><svg viewBox="0 0 24 24"><path d="M3 14c3-6 6-6 9 0s6 6 9 0"/></svg></span>'
            f'<span><b>By {esc(AUTHOR)}</b><small><time datetime="{updated}">Updated {esc(updated_text)}</time> · {g["read"]} min read</small></span></div>'
            f'<p class="lead">{esc(g["lead"])}</p>{thumbnail_html(g, article=True)}'
            f'<nav class="toc" aria-label="On this page"><b>On this page</b><ol>{toc}</ol></nav>'
            + "".join(body) +
            f'<section class="grels" aria-labelledby="rel-h"><h2 id="rel-h">Related guides</h2>{rel}</section></article>')


def card_html(g):
    image = thumbnail_html(g) or f'<span class="gimg">{icon(g["icon"], 34)}</span>'
    return (f'<a class="gcard" data-cat="{esc(g["cat"])}" href="/guides/{esc(g["slug"])}">{image}'
            f'<span class="gtxt"><span class="gcat">{esc(CAT_NAME[g["cat"]])}</span><b>{esc(g["title"])}</b><span class="gmeta">{g["read"]} min read</span></span></a>')


def index_html():
    chips = '<button type="button" class="gf" data-cat="" aria-pressed="true">All</button>' + "".join(
        f'<button type="button" class="gf" data-cat="{c}" aria-pressed="false">{esc(n)}</button>' for c, n in CATS)
    cards = [card_html(g) for g in list_guides()]
    grid = "".join(cards[:2]) + '<div class="adanchor gwide" data-ad="guides"></div>' + "".join(cards[2:])
    return (f'<article class="page gpage gindex" data-page="guide" lang="en"><h1>Guides</h1>'
            f'<p class="lead">Step-by-step help for forms, photos, Reels and WhatsApp, written by the WaveRise team.</p>'
            f'<div class="gfilt" role="group" aria-label="Topics">{chips}</div><div class="ggrid">{grid}</div></article>')


def home_cards_html():
    available = {g["slug"]: g for g in list_guides()}
    picks = [s for s in HOME_PICKS if s in available]
    picks += [s for s in available if s not in picks]
    return "".join(f'<a class="hguide" href="/guides/{esc(s)}"><span class="gimg">{icon(available[s]["icon"])}</span>'
                   f'<span><b>{esc(available[s]["title"])}</b><small>{esc(CAT_NAME[available[s]["cat"]])} · {available[s]["read"]} min read</small></span></a>'
                   for s in picks[:3])


def popular_html():
    return "".join(f'<a href="/guides/{esc(g["slug"])}">{esc(g["title"])}</a>' for g in list_guides()[:3])


def article_ld(g, base):
    url = f"{base}/guides/{g['slug']}"
    return {"@context": "https://schema.org", "@graph": [
        {"@type": "Article", "headline": g["title"], "description": g["desc"], "datePublished": g.get("_published", UPDATED), "dateModified": g.get("_updated", UPDATED),
         "author": {"@type": "Organization", "name": AUTHOR, "url": base + "/about"},
         "publisher": {"@type": "Organization", "name": "WaveRise", "logo": {"@type": "ImageObject", "url": base + "/icon-512.png"}},
         "mainEntityOfPage": url, "inLanguage": article_language(g), **({"image": base + g["thumbnail"]} if g.get("thumbnail") else {})},
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Guides", "item": base + "/guides"},
            {"@type": "ListItem", "position": 2, "name": g["title"], "item": url}]}]}
