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
    {'slug': 'animate-a-reel-title-on-android',
     'cat': 'video',
     'icon': 'video',
     'read': 7,
     'tool': ('Motion Studio', '/motion-studio'),
     'title': 'Make a Five-Second Reel Title on Android',
     'desc': 'Animate a vertical Reel title with two keyframes in Motion Studio. Follow a five-second Android '
             'example, fix unreadable text and check your export in Reel Safe Zone.',
     'lead': 'A good Reel opening gives the viewer time to understand what the video is about. Make a five-second '
             'moving title on your phone, without learning a complicated editing timeline. This beginner practice '
             'uses an original title, a short entrance and a readable hold. Then we will check the saved video '
             'against adjustable overlay guides before posting.',
     '_updated': '2026-12-27',
     '_published': '2026-12-19',
     'thumbnail': '/guide-thumbs/animate-a-reel-title-on-android.svg',
     'thumbnail_alt': 'Three vertical preview frames show a transparent starting title, the title rising, and the '
                      'readable final title held until five seconds.',
     'sections': [('prepare',
                   '1. Plan the title before opening the editor',
                   '<p>Choose an opening that makes sense even if the viewer has muted the video. Suppose you filmed '
                   'a morning bicycle ride and want the words “My morning ride” to introduce it. That is enough '
                   'information for the first shot. The location and other details can appear later in the actual '
                   'video. A title with twelve words takes longer to read and often needs a smaller font, '
                   'particularly on a narrow phone.</p><p>Start with a photo you took yourself, or make the first '
                   'practice over a plain background. The recipe below works without imported media. When you add '
                   'your own photo, choose one with clear space near its middle, not a crowded image full of faces or '
                   'signage. Motion Studio edits media on your device, so keep the browser tab open and keep the '
                   'original file separately.</p>'),
                  ('setup',
                   '2. Set up a five-second portrait project',
                   '<p>Open <a href="/motion-studio">Motion Studio</a>. Try <b>Load sample</b> and press Play if you '
                   'want to see how the existing layers move. For your own project, choose <b>New project</b> and confirm replacing the sample. Select '
                   '<b>9:16</b> from Frame and set Length to <b>5 s</b>. On a phone, scroll down from the Preview to '
                   'the Layers and Inspector panels. You do not need to switch to landscape.</p><p>Tap <b>+ Text</b>, '
                   'select the new text layer and enter <b>My morning ride</b>. Check Start s is 0 and End s is 5; '
                   'these determine when the layer is shown. Set Scale % to 100 for your first try, Rotation to 0 and '
                   'choose a bright colour that contrasts with the background. If you add a photo using + Media, '
                   'ensure your text layer is above the photo in the visible layer list; select the text and use the '
                   'up arrow if necessary.</p><p>The editor shows time below the canvas. Pause playback before moving '
                   'the playhead or entering values. If nothing changes after typing, tap away from the field to '
                   'finish the edit and check that the correct layer is selected. Each layer has its own properties '
                   'and keyframes.</p>'),
                  ('keys',
                   '3. Create the two keyframes',
                   "<p>A keyframe stores the layer's position, scale, rotation and opacity at a specific time. The "
                   'editor calculates the movement between stored values. In this example the title begins slightly '
                   'below its final position and invisible, rises into view, and then stays still for the rest of the '
                   'clip.</p><ol><li>Move the playhead to <b>0.00 s</b>. With the text selected, enter X = 50, Y = '
                   '72, Opacity % = 0, Scale % = 100 and Rotation = 0. Tap <b>Set keyframe</b>. A diamond at zero '
                   'should appear below the keyframe controls.</li><li>Move the playhead to <b>0.80 s</b>. Leave X at '
                   '50. Change Y to 58 and Opacity % to 100. Leave the scale and rotation unchanged. Choose Smooth '
                   'easing and tap <b>Update keyframe</b> at this new time (editing values automatically creates the second marker). There should now be two diamond markers. Tap '
                   'either to revisit its values.</li><li>Press Play and look at the whole five-second preview. The '
                   'title should travel upward as it fades in, then remain readable. It is normal that the first '
                   'frame contains no visible text: that is the zero-opacity start.</li></ol><p>These numbers are an '
                   'example, not a requirement. Y is measured from the top of the frame, so reducing Y makes the '
                   'title move upward. In a later version you might use Y = 65 at the start and 54 at the end for a '
                   'smaller movement. Keep one parameter change at a time when learning so that you can tell what '
                   'caused the effect.</p>'),
                  ('readability',
                   '4. Review the readable hold',
                   '<p>Scrub to around half a second, then to one second, and finally to four seconds. At the first '
                   'point the entrance is underway. At the second point the title should be settled. At four seconds '
                   'it should still be visible in the same place. If you rush the title off-screen, the viewer has to '
                   'pause the video just to read it. Let the short entrance be the movement; give the words room to '
                   'breathe after it.</p><p>For a video with alternating bright and dark areas, bright lettering '
                   'alone is not enough. Add a lower shape layer behind the text, choose a dark colour and adjust its '
                   'scale and opacity until it supports the letters without hiding the main subject. Or select a '
                   'simpler part of your photo for the title. Pause on the brightest frame and the darkest frame and '
                   'look at the entire word, including any punctuation. If a word disappears in either frame, '
                   'strengthen the contrast before exporting.</p><p>Read the sentence on your own phone at ordinary '
                   'viewing distance. If the final word extends beyond the canvas or appears cramped, shorten the '
                   'wording before shrinking the scale. A clear title such as “Morning ride” is better than tiny text '
                   'saying “My beautiful morning bicycle ride with my friends.” Avoid placing the text at the bottom '
                   'simply because there is empty space there: the posting app may overlay buttons and a '
                   'caption.</p>'),
                  ('export',
                   '5. Export a file and inspect it',
                   '<p>Press Export in the top bar. The browser records the composed frames locally, and the progress '
                   'message tells you to keep the tab open. Leave the screen on and wait for the ready message. If '
                   'your browser creates a WebM file instead of MP4, do not change the filename extension to make it '
                   'appear compatible. Check whether the app you want to use accepts it, or export from a browser '
                   'that supports MP4. Motion Studio supports projects up to thirty seconds; the five-second test '
                   'limits the time and memory needed for your first experiment.</p><p>When a download finishes, open '
                   "the actual file in the phone's video player. Watch the first second and the last second to check "
                   'that the title rises and holds, and listen if your project includes audio. The finished download '
                   'should be a video, not a screenshot of the canvas. If using a video as a background, confirm the '
                   'visible portion is what you wanted. If export stops after switching tabs, reopen Motion Studio '
                   'and try again while staying on the same tab.</p>'),
                  ('safe-zone',
                   '6. Test your result with Reel Safe Zone',
                   '<p>Open <a href="/reel-safe-zone">Reel Safe Zone</a> and choose the saved video from your device. '
                   'The coloured regions help you plan where important content should not sit. Review three moments: '
                   'the title as it enters, the widest visible line, and the lowest position where there is readable '
                   'text. Keep the complete title inside the guide; a centre point that looks acceptable does not '
                   'mean both ends of the line are clear.</p><p>The checker is a preview, not a video editor. If the '
                   'text overlaps the tinted area, go back to Motion Studio and move it inward at the appropriate '
                   "keyframes, then export again. Use the posting app's own preview as the last check before sharing: "
                   'interface layouts and captions differ between accounts and devices. The adjustable guides do not '
                   'promise an exact permanent safe region for every Reel.</p>'),
                  ('troubleshoot',
                   '7. Fix the most common beginner problems',
                   '<ul><li><b>Title stays invisible:</b> select the title layer and tap the marker at 0.80 s. Verify '
                   'opacity is 100, End s is 5, and the layer is above any full-screen media.</li><li><b>Title jumps '
                   'instead of rising:</b> ensure the two markers are at different times, and Ease is Smooth rather '
                   'than Hold. Play from the start instead of judging just the final image.</li><li><b>Title vanishes '
                   'before five seconds:</b> review Start s and End s, then check that the final marker has the '
                   'intended visible pose. Do not add a fade-out marker until the first practice '
                   'works.</li><li><b>Download fails:</b> try a shorter project with no background media first, close '
                   'unrelated tabs to free memory, and keep Motion Studio visible during the export. Preview alone '
                   'does not guarantee your browser supports video recording.</li><li><b>Text overlaps the posting '
                   'controls:</b> move the entire line farther inward, shorten it, or choose a smaller scale. Recheck '
                   'the saved file rather than relying on the original preview.</li></ul><p>Once this example is '
                   'working, replace the words with your own and change just the colour or entrance distance. Save a '
                   'fresh export and compare it with the first version. You will learn which small changes improve '
                   'readability without losing the movement that attracted attention.</p>')],
     'related': ['check-reel-caption-placement', 'make-ringtone-from-video-android']},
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

    {'slug': 'resize-photo-20-50-kb-exam-forms',
     'cat': 'forms',
     'icon': 'forms',
     'read': 6,
     'tool': ('Photo MB to KB', '/photo-mb-to-kb'),
     'title': 'Resize an Exam Form Photo to 20–50 KB on Android',
     'desc': 'Make a JPG between 20 and 50 KB on your phone, with exact pixels if required. Follow a worked '
             'example and check why a form rejects your photo.',
     'lead': 'An application portal can reject a perfectly clear photo because the file is too large, too '
             'small, the wrong format or the wrong dimensions. This guide walks through a sample 20–50 KB '
             'JPG requirement without a computer, using WaveRise Photo MB to KB. Treat the example as '
             'practice, not the rules for a particular exam. Read the current notification and form '
             'instructions before preparing your own photo.',
     '_updated': '2026-12-26',
     'thumbnail': '/guide-thumbs/resize-photo-20-50-kb-exam-forms.svg',
     'thumbnail_alt': 'Illustrative form checklist showing a JPG photo, 200 by 230 pixels and a file size '
                      'between 20 and 50 KB.',
     'sections': [('what',
                   '1. Read four details before editing',
                   '<p>Keep the notification open in another tab, or write its photo requirements on a '
                   'piece of paper. There are four independent checks: file format, minimum and maximum '
                   'file size, pixel dimensions, and the appearance of the person in the photo. A good file '
                   'satisfies all four; reaching a particular number of kilobytes alone is not enough.</p>\n'
                   '<ul><li><b>Format:</b> note whether the portal explicitly accepts JPG or JPEG. A PNG '
                   'with its filename changed to .jpg is still a PNG.</li><li><b>Size:</b> distinguish a '
                   'maximum such as 50 KB from a range such as 20–50 KB. The range has a minimum '
                   'too.</li><li><b>Dimensions:</b> record width first, then height. The numbers in pixels '
                   'are not the same as the centimetres on a printed photo.</li><li><b>Photo rules:</b> '
                   'check the background, recency, framing, glasses, name/date requirements and whether the '
                   'portal requires a live camera capture instead of a file.</li></ul>\n'
                   '<p>For a practice example, assume the instructions say JPG, 20–50 KB and 200 × 230 px. '
                   'We will use those three file constraints, without assuming anything about a real '
                   'recruitment notice. If your portal wants a live photo, follow the capture instructions '
                   'there instead of trying to upload a resized picture.</p>'),
                  ('source',
                   '2. Prepare one clear original photo',
                   '<p>A tiny file cannot bring back details that were missing in the original. Stand in '
                   'even light, face the camera straight on and leave some space around your head and '
                   'shoulders. Avoid taking a low-resolution photograph of a printed photograph if a clear '
                   'original is available. Do not apply face-smoothing filters, beauty alterations or other '
                   'edits that make your identification photo less accurate.</p>\n'
                   '<p>Keep this original in Gallery or Files. Work on a new downloaded copy, not the only '
                   'version you have. If the notice requires a printed name and date underneath the '
                   'photograph, make those additions using <a href="/photo-with-name-and-date">Photo with '
                   'Name &amp; Date</a> first; verify the actual photo date and spelling. Then resize the '
                   'finished image once. Repeatedly opening and resaving an already compressed JPG tends to '
                   'discard more image detail.</p>\n'
                   '<p>The resize tool can centre-crop an image when both output dimensions are given. '
                   'Start from a portrait with enough room at the edges so that changing the shape will not '
                   'cut off your head. If the preview crops too much, return to the original and choose a '
                   'better framing before you try a second export.</p>'),
                  ('steps',
                   '3. Follow the sample 20–50 KB workflow',
                   '<ol>\n'
                   '<li>Open <a href="/photo-mb-to-kb">Photo MB to KB</a> in your phone\'s browser. Tap '
                   '<b>Choose photo</b> and select the original image from Gallery or Files.</li>\n'
                   '<li>When the size choices appear, tap <b>Type my own</b>. Set <b>Largest size (KB)</b> '
                   'to <b>50</b> and <b>Smallest size (KB)</b> to <b>20</b>.</li>\n'
                   '<li>For this example, enter <b>200</b> in Width (px) and <b>230</b> in Height (px). '
                   'Only enter these values if your real form asks for them. Leave the dimensions empty '
                   'when the notice only specifies file size.</li>\n'
                   '<li>Tap <b>Make it fit</b>. Wait for the result. The browser displays the original '
                   'size, output size and dimensions. Read any warning before downloading.</li>\n'
                   '<li>Check that the result is within the chosen range, then tap <b>Download</b>. Open '
                   'the downloaded JPG in Files and inspect the image before attaching it.</li>\n'
                   '</ol>\n'
                   '<p>There is also an <b>Exam presets</b> choice with shortcuts for some exams. Use it '
                   'only when the preset agrees with the official notice for your application. The preset '
                   'is not a promise that every recruitment portal uses the same settings.</p>\n'
                   '<p>If the form says only “under 50 KB” with no minimum and no exact dimensions, the '
                   '<b>Under 50 KB</b> shortcut is enough for file size. It is not appropriate to use that '
                   'shortcut alone if the portal also wants a minimum of 20 KB or a specific image width '
                   'and height.</p>'),
                  ('check',
                   '4. Understand the result before attaching the file',
                   '<p>Imagine the result card displays 32.4 KB and 200 × 230 px. This is an illustrative '
                   'result, not a guaranteed output from every photograph. For our example the size lies '
                   'within the permitted interval, and the dimensions match. An output of 16 KB would be '
                   'too small; an output of 51 KB would be too large. A 35 KB image at 230 × 200 px has the '
                   'right size but the wrong orientation and dimensions.</p>\n'
                   '<p>WaveRise calculates KB using 1,024 bytes. Some portals or file managers use '
                   'different rounding, so avoid relying on an output right at a boundary if the portal '
                   'rejects it. For instance, you could choose a narrower target range of 22–48 KB inside '
                   "the example's permitted range to leave room for those differences. You still need to "
                   'read the displayed result.</p>\n'
                   '<p>When a fixed-size photo is naturally smaller than the minimum, the tool may add JPEG '
                   'data to reach the requested lower limit without altering the visible picture. That does '
                   'not add facial detail. If a portal rejects the output, use a different valid photograph '
                   'or follow its own instructions; its validator can apply more rules than file size.</p>\n'
                   '<p>Look at the downloaded copy rather than relying on the preview of the original. Can '
                   'you recognise the person at normal viewing size? Is the head completely within the '
                   'frame? Is the image upright? If any answer is no, retake or reframe your own photo and '
                   'repeat the process from the original.</p>'),
                  ('rejects',
                   '5. What to do when the form still rejects it',
                   '<ul>\n'
                   '<li><b>Wrong file format:</b> choose the new JPG from Downloads. Renaming a PNG, WebP '
                   'or HEIC file does not convert it. The resize tool exports JPEG.</li>\n'
                   '<li><b>File is too large at the required pixels:</b> the tool shows a warning when it '
                   'cannot meet the maximum. Do not ignore the warning or reduce mandatory dimensions. Try '
                   'a better-lit photo against a plainer background, or check whether the portal allows a '
                   'range of dimensions.</li>\n'
                   '<li><b>File is too small:</b> use the custom fields with both minimum and maximum. Do '
                   'not select a smaller maximum than the required minimum.</li>\n'
                   '<li><b>Dimensions do not match:</b> make sure the width and height were entered in the '
                   'correct order. Do not substitute a print measurement in millimetres for pixels.</li>\n'
                   "<li><b>Photo is invalid despite matching the file rules:</b> check the portal's content "
                   'requirements. The file may be an outdated picture, have the wrong background or be '
                   'missing a required date strip.</li>\n'
                   '</ul>\n'
                   '<p>Sometimes the issue is selecting the wrong file. Android may display several nearly '
                   'identical photos in the picker. Open the new file in Downloads, check its name and '
                   'details, and select that exact copy on the application page. If the upload preview is '
                   'missing or blank, stop and verify the file rather than pressing the final submission '
                   'button again and again.</p>'),
                  ('finish',
                   '6. Keep your application photo private and ready',
                   '<p>This particular WaveRise tool creates the JPG in the browser on your device; it does '
                   'not send your selected photograph to WaveRise for resizing. Upload only the final copy '
                   'to the actual application portal. Do not share photographs, application numbers, '
                   'identity details or login codes in public chats while asking for help.</p>\n'
                   '<p>Prepare the signature separately using <a href="/signature-resizer">Signature '
                   'Maker</a> if the form needs one. Save the photo and signature with distinguishable '
                   'names. Before final submission, check that each attachment appears in its intended '
                   'field and that the preview shows the correct person or signature. A file meeting the '
                   'technical limits is not a guarantee of acceptance; the official requirement and review '
                   'are decisive.</p>\n'
                   '<p>For a broader review of your attachments, use the <a '
                   'href="/guides/exam-form-attachments-final-verification">final verification '
                   'checklist</a>. Keep an original copy until the application process is finished so you '
                   'can prepare a new file if a different requirement arises.</p>')],
     'related': ['clean-signature-online-application',
                 'passport-photo-size-print',
                 'exam-form-attachments-final-verification']},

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

    {"slug": "long-video-whatsapp-status", "cat": "whatsapp", "icon": "whatsapp", "read": 6,
     "tool": ("Status Splitter", "/whatsapp-status-splitter"),
     "title": "How to post a long video on WhatsApp Status in parts",
     "seo_title": "How to Post a Long Video on WhatsApp Status in Parts",
     "desc": "Split a longer video into 15, 30 or 60-second parts, post in order from Android, and fix missing or out-of-order clips.",
     "lead": "If your long video gets cut off in WhatsApp Status, post it as a sequence of shorter clips. You can use the gallery trimmer for a video already on your phone, or WaveRise Status Splitter for a supported public video link you own or have permission to share. Here is how to plan the cuts and make sure the entire video plays in the right order.",
     "_updated": "2026-12-25",
     "thumbnail": "/guide-thumbs/long-video-whatsapp-status.svg",
     "thumbnail_alt": "A 75-second video divided into three consecutive clips: 0–30, 30–60 and 60–75 seconds.",
     "sections": [
         ("limit", "1. Check the limit shown on your phone",
          "<p>Open WhatsApp, go to Updates or Status, and select your video. Look at the trimmer before you post. Your installed version may allow a different clip length from another person's phone. Choose a duration that your own preview accepts completely; there is no need to guess from an old tutorial. If it cuts the clip at 30 seconds, choose 30 seconds or less. If it accepts a full minute, longer parts may be convenient.</p>"
          "<p>Keep the original video untouched until you finish. A sequence of Status uploads is not a backup: items may expire and a viewer may miss an item. Save your source in a folder you can find again, and work on copies if you use a video editor.</p>"),
         ("own", "2. Split a video already in your gallery",
          "<ol><li>Open your own video from the gallery in WhatsApp's Status composer. Select the first interval using the video trimmer if the app shows one.</li>"
          "<li>Preview the first interval from beginning to end. Check that its final word or action is not accidentally cropped. Publish it to your intended audience.</li>"
          "<li>Choose the same original file again, move the trimmer to the next interval, and confirm that the start matches the previous end.</li>"
          "<li>Repeat until the final seconds of the original are included. If your trimmer is too difficult to control precisely, use your phone's built-in video editor to save separate clips, then select each numbered copy in order.</li></ol>"
          "<p>For sensitive family or personal recordings, the gallery method means you do not have to paste a public link into an online tool. Remember that publishing a Status itself shares the chosen video with your selected contacts. Review that audience before sending the first part.</p>"),
         ("example", "3. A worked example: 75 seconds",
          "<p>Suppose you recorded a 1 minute 15 second garden tour, and your Status composer accepts 30-second clips. Divide the 75 seconds into three parts:</p>"
          "<ul><li><b>Part 1 — 0:00 to 0:30:</b> introduce the garden.</li><li><b>Part 2 — 0:30 to 1:00:</b> continue the walk.</li><li><b>Part 3 — 1:00 to 1:15:</b> finish the tour.</li></ul>"
          "<p>The last clip is only 15 seconds; do not discard it because it is shorter. If timing the cuts manually, note the intervals before opening the editor. Each new clip starts exactly where the previous one ends. For a narrated video, a natural pause slightly before the maximum duration may make a better cut than splitting in the middle of a sentence. Adjust the next start to that same point so nothing is skipped.</p>"
          "<p>Use recognizable names such as garden-01.mp4, garden-02.mp4 and garden-03.mp4 when your editor lets you name copies. These are example filenames, not a required format. A short caption such as 1/3, 2/3 or 3/3 will help a viewer recognize the order even if they open a later clip first.</p>"),
         ("split", "4. Split a supported public video link with WaveRise",
          "<p>If you have a supported public link to your own video or one whose creator has authorized downloading and sharing, open <a href=\"/whatsapp-status-splitter\">WaveRise Status Splitter</a>. On this page you paste a link; it is not the gallery-file trimmer described above.</p>"
          "<ol><li>Copy the link using the source application's Share or Copy link option. Paste it in the WaveRise link box and tap the gold send button.</li>"
          "<li>Wait for the video preview and its detected duration. Choose 15, 30 or 60 seconds to match the clip length your WhatsApp accepts. WaveRise lists the numbered parts and their start and end times.</li>"
          "<li>Tap Part 1 to download its MP4, then Part 2 and the remaining parts. Each part downloads separately. Save them before moving on so you can tell which files are complete.</li>"
          "<li>If your browser supports file sharing, the share button can open the phone's system share sheet. Otherwise open WhatsApp directly and choose the saved videos from your gallery. This is a manual upload: WaveRise does not publish Status items on your behalf.</li></ol>"
          "<p>The current link splitter accepts videos up to 10 minutes when a usable source and duration are available. Private, removed or restricted posts may be unavailable. If the preview cannot load, don't keep retrying an inaccessible link. Use the original copy of your own video or ask the creator for permission and a file.</p>"),
         ("order", "5. Upload in order and check the result",
          "<p>Once you have all parts, open each downloaded file and check that it plays. Your recent gallery may sort by file creation time rather than the sequence of the story, and downloads can finish in an unexpected order. Use the part numbers, file duration and preview rather than simply tapping the first three thumbnails.</p>"
          "<p>Post the first part to Status, wait until WhatsApp shows it as uploaded, then continue with the next. If your app lets you select several media items at once, confirm their displayed order before publishing. Go back to your own Status and play through the sequence. Listen to the sentence at each join and check that the last clip includes the intended ending.</p>"
          "<p>When using mobile data, wait for the upload to finish rather than assuming a progress indicator means everything was delivered. If one part is still pending, avoid uploading the rest repeatedly. A duplicate clip is more confusing than a short wait. You can also save the parts for later and post the sequence when you have a more reliable connection.</p>"),
         ("small", "6. Fix missing, cropped or slow clips",
          "<ul><li><b>Last seconds missing:</b> compare the final saved clip against the original duration. If the app trimmed it again, cut shorter segments using the actual composer limit.</li>"
          "<li><b>Words or action repeat:</b> check adjacent clip end and start times. When editing a copy, avoid changing its playback speed or reusing a clip from a prior edit.</li>"
          "<li><b>Video looks cut off at the edges:</b> preview it in Status and use <a href=\"/reel-safe-zone\">Reel Safe Zone</a> as a visual reference for keeping important text away from interface overlays. The WhatsApp interface is different, so do a final check in WhatsApp itself.</li>"
          "<li><b>Upload slow:</b> shorter clips may be easier to send over a weak connection. For supported links you may also try <a href=\"/compress-video-for-whatsapp\">Make it small</a> to create a lighter MP4; for local files, use a trusted editor and compare its smaller copy to the original.</li>"
          "<li><b>Parts open in the wrong order:</b> inspect the filenames or the visible duration and upload them one at a time. Use a numbered caption when the story depends on the sequence.</li></ul>"
          "<p>Before the final upload, check three things: every interval is present, the clips play on your phone, and you have permission to share everything visible and audible. This is especially important with other people's faces, private locations or copyrighted footage. When these checks pass, you can post the full sequence without relying on a single clip longer than your app accepts.</p>"),
     ], "related": ["trim-video-without-missing-the-action", "check-reel-caption-placement", "animate-a-reel-title-on-android"]},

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
