use std::{env, path::PathBuf, process::Command};
fn main() {
    let out = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR"));
    let status = Command::new("glib-compile-resources")
        .args(["data/hyprdesk.gresource.xml", "--target"])
        .arg(out.join("hyprdesk.gresource"))
        .args(["--sourcedir=data"])
        .status().expect("glib-compile-resources is required to embed GTK assets");
    assert!(status.success(), "failed to compile GTK resource bundle");
    println!("cargo:rerun-if-changed=data/hyprdesk.gresource.xml");
    println!("cargo:rerun-if-changed=data/style.css");
    println!("cargo:rerun-if-changed=data/style-light.css");
}
