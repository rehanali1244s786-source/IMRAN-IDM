#!/usr/bin/env python3
"""Apply Windows activation hooks to branded Mister Download Manager v0.6.1 source."""
from pathlib import Path
import argparse, shutil
P=Path(__file__).resolve().parent

def replace(text,old,new,path):
    count=text.count(old)
    if count!=1: raise ValueError(f'{path}: anchor count {count}; expected exactly 1. Use v0.6.1 source.')
    return text.replace(old,new,1)

def playlist_changes(src):
    """Add an explicit one-click action to the existing native video dialog."""
    playlist = src / "playlistdlg.rs"
    video = src / "videodlg.rs"
    p = playlist.read_text(encoding="utf-8")
    v = video.read_text(encoding="utf-8")
    # Only a normal listing completion can enable Download all. Stopping a
    # listing with no known total must never imply that it is complete.
    p = replace(p, "    capped: bool,", "    finished: bool,\n    capped: bool,", playlist)
    if p.count("            capped: false,") != 2:
        raise ValueError("Expected playlist and sample initializers")
    p = p.replace("            capped: false,", "            finished: false,\n            capped: false,")
    p = replace(p, "                self.listing = Some(l);",
                "                self.finished = false;\n                self.listing = Some(l);", playlist)
    p = replace(p, "        self.listing = None;",
                "        self.listing = None;\n        self.finished = true;", playlist)
    p = replace(p, "    pub fn middle(&mut self, ui: &mut Ui, o: Pos2, status: Option<f32>, width: f32, grown: f32) {",
                "    pub fn middle(&mut self, ui: &mut Ui, o: Pos2, status: Option<f32>, width: f32, grown: f32) -> bool {", playlist)
    call = "        self.buttons(ui, pos2(o.x, o.y + grown), width, self.entries.len());"
    p = replace(p, call, call[:-1], playlist)
    p = replace(p, "    fn buttons(&mut self, ui: &mut Ui, o: Pos2, width: f32, n: usize) {",
                '''    fn can_download_all(&self) -> bool {
        self.finished && !self.listing() && !self.more && !self.short()
            && !self.capped && self.error.is_none() && !self.asking()
            && self.entries.iter().any(|e| !e.unavailable)
    }

    fn select_available(&mut self, select: bool) {
        self.chosen = 0;
        for (checked, entry) in self.checked.iter_mut().zip(&self.entries) {
            *checked = select && !entry.unavailable;
            self.chosen += usize::from(*checked);
        }
    }

    fn buttons(&mut self, ui: &mut Ui, o: Pos2, width: f32, n: usize) -> bool {''', playlist)
    p = replace(p, "        let third = if self.listing.is_some() {",
                '''        let complete = self.can_download_all();
        let third = if complete {
            crate::i18n::mark("Download all")
        } else if self.listing.is_some() {''', playlist)
    p = replace(p, '''        if all || none {
            self.chosen = 0;
            for (c, e) in self.checked.iter_mut().zip(&self.entries) {
                *c = all && !e.unavailable;
                self.chosen += usize::from(*c);
            }
        }''', '''        let download_all = complete && winui::button(
            ui,
            r(o, third_at.0, 222.0, third_at.1, 21.0),
            third,
            ButtonKind::Normal,
            false,
            None,
        ).on_hover_text("Start every available video in this playlist, including unchecked videos.").clicked();
        if all || none || download_all {
            self.select_available(all || download_all);
        }''', playlist)
    end = "        winui::text_right(&p, o.x + width - 11.0, o.y + 235.0, &chosen, winui::MUTED());"
    p = replace(p, end, end + "\n        download_all", playlist)
    # Keep the click local to one frame. Never queue a stale request on a later lookup.
    anchor = "        // A playlist's or a channel's videos (#69), or the video's choices."
    v = replace(v, anchor, "        let mut download_all = false;\n" + anchor, video)
    v = replace(v, "            list.middle(", "            download_all = list.middle(", video)
    anchor = "        if ready && (now || later) {"
    v = replace(v, anchor, '''        if ready && download_all && !asking {
            self.start_now = Some(true);
            return Outcome::Done(());
        }
''' + anchor, video)
    test = "    #[test]\n    fn a_list_that_came_short_says_why() {"
    p = replace(p, test, '''    #[test]
    fn one_click_playlist_requires_a_complete_list_and_skips_unavailable() {
        let mut v = PlaylistView::sample("");
        assert!(!v.can_download_all());
        v.finished = true;
        v.select_available(false);
        assert_eq!(v.chosen(), 0);
        assert!(v.can_download_all());
        v.select_available(true);
        assert!(v.chosen() > 0 && v.chosen() < v.entries.len());
        assert!(v.checked.iter().zip(&v.entries).all(|(c, e)| *c != e.unavailable));
        let add = v.add(
            Path::new("Saved"), true, true, &Default::default(),
            crate::model::Category::Video, Default::default(),
        );
        assert!(add.start_now);
        assert_eq!(add.entries.len(), v.chosen());
        v.more = true;
        assert!(!v.can_download_all());
        v.more = false;
        v.capped = true;
        assert!(!v.can_download_all());
        v.capped = false;
        v.error = Some("Interrupted".into());
        assert!(!v.can_download_all());
        v.error = None;
        v.total = Some(v.entries.len() as u64 + 1);
        assert!(!v.can_download_all());
    }

''' + test, playlist)
    return {playlist: p, video: v}


def transform(root):
    base=root/'crates/app'; app=base/'src/app.rs'; lib=base/'src/lib.rs'; cargo=base/'Cargo.toml'; mod=base/'src/activation.rs'
    if mod.exists():raise ValueError('Activation module already exists. Start with a fresh branded tree.')
    a=app.read_text(encoding='utf-8'); l=lib.read_text(encoding='utf-8'); c=cargo.read_text(encoding='utf-8');
    a=replace(a,'pub struct App {\n    rt:', 'pub struct App {\n    activation: crate::activation::Activation,\n    rt:',app)
    a=replace(a,'        App {\n            rt,\n            items,','        App {\n            activation: Default::default(),\n            rt,\n            items,',app)
    a=replace(a,'    pub fn tick(&mut self, ctx: &egui::Context) {\n','    pub fn tick(&mut self, ctx: &egui::Context) {\n        self.activation.poll(ctx);\n        if !self.activation.ready() { return; }\n',app)
    a=replace(a,'    fn ui(&mut self, ui: &mut Ui, frame: &mut eframe::Frame) {\n        self.paint_frame(ui, frame);','    fn ui(&mut self, ui: &mut Ui, frame: &mut eframe::Frame) {\n        if !self.activation.ready() { self.activation.ui(ui); return; }\n        self.paint_frame(ui, frame);',app)
    for name in ['start','start_video','start_gallery','start_remote','start_zip','start_torrent']:
        anchor=f'    fn {name}(&mut self, id: u64, show: bool) {{\n'
        a=replace(a,anchor,anchor+'        if !self.activation.ready() { return; }\n',app)
    l=replace(l,'mod app;\n','mod app;\nmod activation;\n',lib)
    l=replace(l,'            if mdm_cli::downloads(&cli.args) {\n','            if mdm_cli::downloads(&cli.args) {\n                if !activation::cached_valid_blocking() {\n                    eprintln!("IMRAN IDM: activate in the desktop app before downloading.");\n                    return std::process::ExitCode::FAILURE;\n                }\n',lib)
    l=replace(l,'    let headless = headless::asked(&all);\n','    let headless = headless::asked(&all);\n    if headless && !activation::cached_valid_blocking() {\n        eprintln!("IMRAN IDM: valid activation required for the download server.");\n        return std::process::ExitCode::FAILURE;\n    }\n',lib)
    c=replace(c,'reqwest.workspace = true','reqwest = { workspace = true, features = ["json"] }',cargo)
    return {**playlist_changes(base/'src'),app:a,lib:l,cargo:c,mod:(P/'activation.rs').read_text(encoding='utf-8')}

def fast_video(root, changes):
    """Open cold lookups immediately. Keep original choice IDs across both views."""
    js = root / 'extension/video.js'
    bg = root / 'extension/background.js'
    rs = root / 'crates/app/src/videodlg.rs'
    v, b = (f.read_text(encoding='utf-8') for f in (js, bg))
    d = changes[rs]
    import base64, re
    logo = base64.b64encode((js.parent/'icons/icon-48.png').read_bytes()).decode('ascii')
    v, count = re.subn(r'const LOGO = "data:image/png;base64,[^"]+";', 'const LOGO = "data:image/png;base64,' + logo + '";', v)
    if count != 1: raise ValueError('Missing video button icon')
    v = v.replace('Sending to MDM...', 'Sending to IMRAN IDM...').replace('Added to MDM', 'Added to IMRAN IDM').replace("MDM didn't answer", "IMRAN IDM didn't answer").replace('"Get MDM"', '"Get IMRAN IDM"')
    v = replace(v, 'const LOOK_DELAY_MS = 600;', 'const LOOK_DELAY_MS = 300;', js)
    old = '''      if (!usable(l) || l.state === "busy") l = startLook(c, true);
      if (!l) return await useWindow(playedJob(j, l));
      if (l.state === "pending") await within(l.done, LOOKUP_MS);'''
    v = replace(v, old, '''      // Never wait for metadata on a main-button click. A ready menu can
      // still use its cached token. A click while polling gets exactly one window.
      if (!row && (!usable(l) || l.state === "pending" || l.state === "busy")) {
        return await useWindow(playedJob(j, l));
      }''', js)
    # A single idle port for local video requests. Never queue a click behind a
    # poll, retry a posted command, or send private browsing over a reused port.
    b = replace(b, 'async function native(message, ms = HOST_WAIT) {', '''let videoPort = null;
let videoInFlight = false;
let videoIdle;
function sendVideoHost(sent, ms) {
  if (SAFARI || !ext.runtime.connectNative || sent.private || videoInFlight ||
      !(sent.video === true || sent.videoPick || sent.videoLookup || sent.videoPoll)) {
    return ext.runtime.sendNativeMessage(HOST, sent);
  }
  clearTimeout(videoIdle);
  try {
    if (!videoPort) {
      const created = ext.runtime.connectNative(HOST);
      created.onDisconnect.addListener(() => {
        void ext.runtime.lastError;
        if (videoPort === created) videoPort = null;
      });
      videoPort = created;
    }
  } catch {
    return ext.runtime.sendNativeMessage(HOST, sent);
  }
  const port = videoPort;
  videoInFlight = true;
  return new Promise((resolve, reject) => {
    const close = () => {
      if (videoPort === port) videoPort = null;
      try { port.disconnect(); } catch {}
    };
    const finish = (answer, error) => {
      clearTimeout(timer);
      port.onMessage.removeListener(reply);
      port.onDisconnect.removeListener(lost);
      videoInFlight = false;
      if (error) { close(); reject(error); }
      else { videoIdle = setTimeout(close, 15000); resolve(answer); }
    };
    const reply = answer => finish(answer, null);
    const lost = () => finish(null, new Error(ext.runtime.lastError?.message || "no answer"));
    const timer = setTimeout(() => finish(null, new Error("no answer")), ms);
    port.onMessage.addListener(reply);
    port.onDisconnect.addListener(lost);
    try { port.postMessage(sent); } catch (e) { finish(null, e); }
  });
}

async function native(message, ms = HOST_WAIT) {''', bg)
    b = replace(b, 'withTimeout(ext.runtime.sendNativeMessage(HOST, sent), ms)', 'withTimeout(sendVideoHost(sent, ms), ms)', bg)
    b = replace(b, 'async function playingVideo(sender, at) {', 'async function playingVideo(sender, at, timeout = 3000) {', bg)
    b = replace(b, '      3000,\n    );\n    const id = found', '      timeout,\n    );\n    const id = found', bg)
    b = replace(b, 'const playing = await playingVideo(sender, m.at);', 'const playing = await playingVideo(sender, m.at, isYouTube(named) ? 450 : 3000);', bg)
    d = replace(d, '        let mut download_all = false;', '''        let mut quick_video = false;
        let mut download_all = false;''', rs)
    d = replace(d, '            self.rows.selected = Some(self.chosen).filter(|c| *c < choices.len());',
                '''            // Keep the real choice indices. A resolution click prefers compatible
            // source streams, without substituting a lower resolution.
            let mut by_height = std::collections::BTreeMap::<u32, usize>::new();
            let mut extra = Vec::new();
            let rank = |c: &Choice| (
                mdm_tools::resolve::is_compatible(c),
                c.codec.as_deref() == Some("H.264"),
                c.ext == "mp4",
                c.fps.unwrap_or(0),
            );
            for (i, c) in choices.iter().enumerate() {
                if let Some(h) = c.height.filter(|h| *h > 0) {
                    let row = by_height.entry(h).or_insert(i);
                    if rank(c) > rank(&choices[*row]) { *row = i; }
                } else { extra.push(i); }
            }
            let visible: Vec<usize> = by_height.into_values().rev().chain(extra).collect();
            let selected = visible.iter().position(|&i| i == self.chosen ||
                (choices[i].height.is_some() &&
                 choices.get(self.chosen).is_some_and(|c| c.height == choices[i].height)));
            let simple_label = |c: &Choice| match c.height {
                Some(2160) => "4K (2160p)".to_owned(),
                Some(h) if h > 0 => format!("{h}p"),
                _ => choice_label(&c.label).to_string(),
            };
            if self.rows.selected != selected && let Some(row) = selected {
                self.rows.show_row(row, 8);
            }
            self.rows.selected = selected;''', rs)
    start = d.index('            self.rows.name = crate::i18n::t("Quality");')
    end = d.index('            // Wrapped in the empty list', start)
    block = d[start:end]
    for old, new in [('choices.len(),\n                17.0,','visible.len(),\n                17.0,'),
                     ('&choices[i]', '&choices[visible[i]]'),
                     ('"video-choices", choices.len()', '"video-choices", visible.len()'),
                     ('choices[i].label', 'choices[visible[i]].label'),
                     ('if let Some(i) = picked {','if let Some(&i) = picked.and_then(|row| visible.get(row)) {')]:
        block = replace(block, old, new, rs)
    block = replace(block,'let label = choice_label(&c.label);','let label = simple_label(c);',rs)
    block = replace(block,'choices[visible[i]].label.clone()', 'simple_label(&choices[visible[i]])',rs)
    block = replace(block,'if let Some(i) = ev.picked {', '''if let Some(i) = ev.clicked.or(ev.picked) {
                quick_video = ev.clicked.is_some() && visible.get(i)
                    .is_some_and(|&idx| choices[idx].height.is_some());
                if quick_video { self.container = Container::Mp4; }''',rs)
    d = d[:start] + block + d[end:]
    d = replace(d, '        if ready && download_all && !asking {',
                   '        if ready && (download_all || quick_video) && !asking {',rs)
    d = replace(d, '        let can = ffmpeg && video;', '''        if video {
            self.container = Container::Mp4;
            winui::combo_light_named(ui, rc, &["MP4"], 0, false, "video-container", "File type");
            return false;
        }
        let can = ffmpeg && video;''',rs)
    d = replace(d, '        self.container = container;', '        let _ = container;\n        self.container = Container::Mp4;', rs)
    pl = root/'crates/app/src/playlistdlg.rs'
    p = replace(changes[pl], 'const HEIGHTS: [u32; 6] = [2160, 1440, 1080, 720, 480, 360];',
                'const HEIGHTS: [u32; 8] = [2160, 1440, 1080, 720, 480, 360, 240, 144];', pl)
    p = replace(p, 'label: crate::i18n::t("Most compatible (H.264 + AAC)").to_owned(),',
                'label: "Automatic compatibility".to_owned(),', pl)
    mod = root/'crates/tools/src/video.rs'
    m = mod.read_text(encoding='utf-8')
    anchor = '                done(progress, saved, f, problems, chapter_files);'
    m = replace(m, anchor, '''                if live.is_none() && f.extension().is_some_and(|e| e.eq_ignore_ascii_case("mp4"))
                    && let Some(ff) = recorder.ffmpeg.as_deref()
                    && let Err(reason) = portable_mp4(&f, ff, progress)
                {
                    let mut state = progress.lock().unwrap();
                    state.merging = None;
                    if state.state != State::Stopped {
                        state.speed = 0.0;
                        state.state = State::Failed(format!("MP4 conversion failed. Original retained. {reason}"));
                    }
                    return;
                }
''' + anchor, mod)
    m += r'''
// Probe the actual file, since a server may substitute a different stream.
fn portable_mp4(file: &Path, ff: &Path, progress: &Mutex<Progress>) -> Result<(), &'static str> {
    use std::process::Stdio;
    let probe = ffprobe_of(ff).ok_or("Missing ffprobe")?;
    let inspect = |path: &Path| -> Result<serde_json::Value, &'static str> {
        let mut c = proc::program(&probe);
        c.args(["-v","error","-show_entries",
            "stream=codec_type,codec_name,pix_fmt,width,height,channels:format=duration",
            "-of","json"]).arg(ff_file(path));
        let out = proc::output(c,"ffprobe",Duration::from_secs(45)).map_err(|_| "Cannot inspect media")?;
        serde_json::from_slice(&out).map_err(|_| "Invalid media metadata")
    };
    let before = inspect(file)?;
    let streams = before["streams"].as_array().ok_or("Missing stream information")?;
    let Some(video) = streams.iter().find(|s| s["codec_type"] == "video") else { return Ok(()) };
    let good_video = |s: &serde_json::Value| s["codec_name"] == "h264" && s["pix_fmt"] == "yuv420p";
    let good_audio = |s: &serde_json::Value| s["codec_name"] == "aac" && s["channels"].as_u64().is_some_and(|n| n <= 2);
    let copy_v = good_video(video);
    let copy_a = streams.iter().filter(|s| s["codec_type"] == "audio").all(good_audio);
    if copy_v && copy_a { return Ok(()); }
    let duration = |x: &serde_json::Value| x["format"]["duration"].as_str()
        .and_then(|v| v.parse::<f64>().ok()).filter(|d| d.is_finite() && *d > 0.0);
    let seconds = duration(&before).ok_or("No duration available")?;
    let mut cmd = proc::program(ff);
    cmd.args(["-nostdin","-hide_banner","-loglevel","error","-n","-i"]).arg(ff_file(file))
       .args(["-map","0:v","-map","0:a?","-map","0:s?","-map_metadata","0","-map_chapters","0","-c","copy"]);
    if !copy_v {
        let encoders = crate::part::encoders(ff);
        if encoders.iter().any(|n| n == "libx264") {
            cmd.args(["-c:v:0","libx264","-preset","veryfast","-crf","19","-pix_fmt:v:0","yuv420p"]);
        } else if encoders.iter().any(|n| n == "libopenh264") {
            let h = video["height"].as_u64().unwrap_or(1080).clamp(144,4320);
            let rate = (h*h*6).clamp(300000,60000000);
            cmd.args(["-c:v:0","libopenh264","-pix_fmt:v:0","yuv420p","-b:v:0"]).arg(rate.to_string());
        } else { return Err("No compatible video encoder"); }
    }
    if !copy_a { cmd.args(["-c:a","aac","-ac","2","-b:a","192k"]); }
    let tmp_dir = file.with_file_name(format!(".imran-{}-{}",std::process::id(),
        std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).unwrap_or_default().as_nanos()));
    std::fs::create_dir(&tmp_dir).map_err(|_| "Cannot create conversion folder")?;
    let tmp = tmp_dir.join("converted.mp4");
    cmd.args(["-movflags","+faststart"]).arg(ff_file(&tmp))
       .stdin(Stdio::null()).stdout(Stdio::null()).stderr(Stdio::null());
    #[cfg(windows)] {
        use std::os::windows::process::CommandExt;
        cmd.creation_flags(0x0800_0000);
    }
    note(progress,"Preparing compatible MP4".into());
    progress.lock().unwrap().merging = Some(None);
    let result = (|| {
        let mut job = cmd.spawn().map_err(|_| "Cannot start ffmpeg")?;
        loop {
            if progress.lock().unwrap().state == State::Stopped {
                let _ = job.kill(); let _ = job.wait(); return Err("Stopped");
            }
            match job.try_wait() {
                Ok(Some(s)) if s.success() => break,
                Ok(Some(_)) => return Err("Encoder stopped"),
                Ok(None) => std::thread::sleep(Duration::from_millis(200)),
                Err(_) => { let _ = job.kill(); let _ = job.wait(); return Err("Encoder unavailable"); }
            }
        }
        let after = inspect(&tmp)?;
        let out = after["streams"].as_array().ok_or("Missing output streams")?;
        let pic = out.iter().find(|s| s["codec_type"] == "video").ok_or("Missing picture")?;
        if !good_video(pic) || pic["width"] != video["width"] || pic["height"] != video["height"]
            || !out.iter().filter(|s| s["codec_type"] == "audio").all(good_audio)
            || ["audio","video","subtitle"].iter().any(|&kind|
                streams.iter().filter(|s| s["codec_type"] == kind).count() !=
                out.iter().filter(|s| s["codec_type"] == kind).count())
            || (duration(&after).ok_or("Missing duration")? - seconds).abs() > 1.0
        { return Err("Output validation failed"); }
        if progress.lock().unwrap().state == State::Stopped { return Err("Stopped"); }
        std::fs::rename(&tmp,file).map_err(|_| "Cannot finalize file")
    })();
    progress.lock().unwrap().merging = None;
    let _ = std::fs::remove_file(&tmp);
    let _ = std::fs::remove_dir(&tmp_dir);
    result
}
'''
    tests = root / 'tools/extension/test.mjs'
    t = tests.read_text(encoding='utf-8')
    old_test = next(line for line in t.splitlines() if '"download: shares the kept look-up"' in line)
    t = replace(t, old_test, '''    assert.ok(!fn("download").includes("await within(l.done"), "a click never waits on the scan");''', tests)
    anchor = '    ok("video download: stale rows fail closed; exact choice sent once while busy");'
    t = replace(t, anchor, anchor + '''
    context.playedJob = j => j;
    for (const look of [null, {state: "pending", done: new Promise(() => {})}, {state: "busy"}]) {
      activeLook = look;
      calls.length = 0;
      const click = context.runDownload();
      assert.deepEqual(calls.map(c => c[0]), ["useWindow"], "dispatch before the first await");
      await click;
    }
    ok("IMRAN IDM: one immediate window for cold, pending and busy clicks");''', tests)
    t = replace(t, '.test(text), `${file} names IDM or the private notes`', '.test(text.replaceAll("IMRAN IDM", "IMRAN")), `${file} names IDM or the private notes`', tests)
    return {js:v,bg:b,tests:t,rs:d,pl:p,mod:m}
def main():
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);parser.add_argument('--dry-run',action='store_true');args=parser.parse_args();changes=transform(args.source);changes.update(fast_video(args.source,changes))
    if not args.dry_run:
        for p,value in changes.items():p.write_text(value,encoding='utf-8')
    print(('Verified' if args.dry_run else 'Applied')+' activation hooks: '+', '.join(p.name for p in changes))
if __name__=='__main__':main()


