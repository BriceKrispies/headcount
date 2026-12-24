//! Gives the Windows program its icon and version details.

fn main() {
    println!("cargo:rerun-if-changed=../../assets_src/icon/icon.ico");
    if std::env::var("CARGO_CFG_WINDOWS").is_ok() {
        let mut r = winresource::WindowsResource::new();
        r.set_icon("../../assets_src/icon/icon.ico");
        r.set("ProductName", "HEADCOUNT").set("FileDescription", "HEADCOUNT");
        r.set("LegalCopyright", "See CREDITS.txt and THIRD-PARTY-LICENSES.txt");
        if let Err(e) = r.compile() {
            println!("cargo:warning=no icon: {e}");
        }
    }
}
