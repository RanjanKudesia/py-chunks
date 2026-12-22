//! Ship PDFium in the wheel.
//!
//! The PDF engine loads PDFium at runtime and looks, among other places, in the
//! folder of the extension module. `liteparse-pdfium-sys` downloads the library
//! into the builder's cache, so copy it (and its licences) into the package,
//! where maturin picks it up (`include` in pyproject.toml).

use std::{env, fs, path::Path, path::PathBuf};

fn main() {
    // `.../lib`, from the `links = "pdfium"` metadata of liteparse-pdfium-sys.
    let lib_dir = PathBuf::from(env::var_os("DEP_PDFIUM_LIB_PATH").expect("DEP_PDFIUM_LIB_PATH"));
    let root = lib_dir.parent().expect("PDFium lib dir has a parent");
    let os = env::var("CARGO_CFG_TARGET_OS").expect("CARGO_CFG_TARGET_OS");
    let (name, from) = match os.as_str() {
        "windows" => ("pdfium.dll", root.join("bin")),
        "macos" => ("libpdfium.dylib", lib_dir.clone()),
        _ => ("libpdfium.so", lib_dir.clone()),
    };

    let package = Path::new("py_chunks");
    // A library left by a build for another platform must not reach this wheel.
    for other in ["pdfium.dll", "libpdfium.dylib", "libpdfium.so"] {
        let _ = fs::remove_file(package.join(other));
    }
    copy(&from.join(name), &package.join(name));

    let licences = package.join("pdfium-licenses");
    fs::create_dir_all(&licences).expect("create pdfium-licenses");
    copy(&root.join("LICENSE"), &licences.join("LICENSE"));
    for entry in fs::read_dir(root.join("licenses")).expect("PDFium third-party licences") {
        let entry = entry.expect("read PDFium licences");
        copy(&entry.path(), &licences.join(entry.file_name()));
    }

    // Run again if the copy is gone or was replaced by another target's build.
    println!("cargo:rerun-if-changed=py_chunks/{name}");
    println!("cargo:rerun-if-changed=build.rs");
}

fn copy(from: &Path, to: &Path) {
    fs::copy(from, to)
        .unwrap_or_else(|e| panic!("copy {} to {}: {e}", from.display(), to.display()));
}
