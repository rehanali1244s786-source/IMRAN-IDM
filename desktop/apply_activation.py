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

def main():
    parser=argparse.ArgumentParser();parser.add_argument('source',type=Path);parser.add_argument('--dry-run',action='store_true');args=parser.parse_args();changes=transform(args.source)
    if not args.dry_run:
        for p,value in changes.items():p.write_text(value,encoding='utf-8')
    print(('Verified' if args.dry_run else 'Applied')+' activation hooks: '+', '.join(p.name for p in changes))
if __name__=='__main__':main()

