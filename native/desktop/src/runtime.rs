use serde::{Deserialize, Serialize};
use std::io::{BufRead, BufReader};
use std::os::windows::io::{AsRawHandle, FromRawHandle, OwnedHandle};
use std::os::windows::process::CommandExt;
use std::path::{Path, PathBuf};
use std::process::{Child, Command, Stdio};
use std::sync::mpsc;
use std::time::Duration;
use std::{env, fs, mem, ptr, thread};
use windows_sys::Win32::System::{JobObjects::*, Threading::CREATE_NO_WINDOW};

#[derive(Clone, Serialize, Deserialize, Default)]
#[serde(default)]
pub struct Settings {
    pub build: PathBuf,
    pub pob: PathBuf,
    pub graphics: PathBuf,
    pub home: PathBuf,
    pub ru: bool,
}

impl Settings {
    pub fn load(config: &Path) -> Self {
        let mut s: Self = fs::read(config)
            .ok()
            .and_then(|b| serde_json::from_slice(&b).ok())
            .unwrap_or_default();
        for (field, key) in [
            (&mut s.home, "ATLAS_HOME"),
            (&mut s.build, "ATLAS_BUILD"),
            (&mut s.pob, "ATLAS_POB"),
            (&mut s.graphics, "ATLAS_GRAPHICS"),
        ] {
            if let Some(value) = env::var_os(key) {
                *field = PathBuf::from(value);
            }
        }
        if s.home.as_os_str().is_empty() {
            s.home =
                PathBuf::from(env::var_os("USERPROFILE").unwrap_or_default()).join(".poe2-atlas");
        }
        if s.build.as_os_str().is_empty() {
            s.build = s.home.join("build.xml");
        }
        if s.pob.as_os_str().is_empty() {
            s.pob = s.home.join("pob");
        }
        if s.graphics.as_os_str().is_empty() {
            s.graphics = s.pob.join("_SimpleGraphic.def.lua");
        }
        s
    }

    pub fn save(&self, config: &Path) -> Result<(), &'static str> {
        fs::create_dir_all(config.parent().ok_or("config")?).map_err(|_| "config")?;
        let tmp = config.with_extension(format!("{}.tmp", std::process::id()));
        fs::write(&tmp, serde_json::to_vec_pretty(self).map_err(|_| "config")?)
            .map_err(|_| "config")?;
        fs::rename(tmp, config).map_err(|_| "config")
    }
}

pub struct Runtime {
    child: Child,
    // Last handle closing also terminates any PoB workers in this job.
    _job: OwnedHandle,
}

fn contain(child: &Child) -> Result<OwnedHandle, &'static str> {
    // SAFETY: fresh, non-inheritable handle. The job owns no process until its
    // limits have been applied. Child's process handle is borrowed for this call.
    unsafe {
        let handle = CreateJobObjectW(ptr::null(), ptr::null());
        if handle.is_null() {
            return Err("job");
        }
        let job = OwnedHandle::from_raw_handle(handle);
        let mut limits: JOBOBJECT_EXTENDED_LIMIT_INFORMATION = mem::zeroed();
        limits.BasicLimitInformation.LimitFlags = JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE;
        if SetInformationJobObject(
            handle,
            JobObjectExtendedLimitInformation,
            (&limits as *const JOBOBJECT_EXTENDED_LIMIT_INFORMATION).cast(),
            mem::size_of_val(&limits) as u32,
        ) == 0
            || AssignProcessToJobObject(handle, child.as_raw_handle()) == 0
        {
            return Err("job");
        }
        Ok(job)
    }
}

#[derive(Deserialize)]
struct Message {
    port: Option<u16>,
    key: Option<String>,
    error: Option<String>,
}

fn address(line: &str) -> Result<String, &'static str> {
    let msg: Message = serde_json::from_str(line).map_err(|_| "startup")?;
    if msg.error.as_deref() == Some("save") {
        return Err("save");
    }
    let port = msg.port.filter(|p| *p > 0).ok_or("startup")?;
    let key = msg
        .key
        .filter(|s| s.len() == 64 && s.bytes().all(|c| c.is_ascii_hexdigit()))
        .ok_or("startup")?;
    Ok(format!("http://127.0.0.1:{port}/start/{key}"))
}

impl Runtime {
    pub fn start(dir: &Path, s: &Settings, personal: bool) -> Result<(Self, String), &'static str> {
        let mut cmd = Command::new(dir.join("python.exe"));
        cmd.current_dir(dir)
            .args([
                "-I",
                "-B",
                "-X",
                "utf8",
                "-m",
                "poe2_atlas.desktop",
                if personal { "personal" } else { "demo" },
            ])
            .creation_flags(CREATE_NO_WINDOW)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null());
        for (key, _) in env::vars_os() {
            if key.to_string_lossy().to_uppercase().starts_with("ATLAS_") {
                cmd.env_remove(key);
            }
        }
        cmd.env("ATLAS_HOME", &s.home);
        if personal {
            cmd.env("ATLAS_BUILD", &s.build)
                .env("ATLAS_POB", &s.pob)
                .env("ATLAS_GRAPHICS", &s.graphics);
        }
        let mut child = cmd.spawn().map_err(|_| "runtime")?;
        let job = contain(&child).map_err(|e| {
            let _ = child.kill();
            let _ = child.wait();
            e
        })?;
        let pipe = child.stdout.take().unwrap();
        let process = Self { child, _job: job };
        let (tx, rx) = mpsc::channel();
        thread::spawn(move || {
            let mut reader = BufReader::new(pipe);
            let mut line = String::new();
            let _ = reader.read_line(&mut line);
            let _ = tx.send(address(&line));
            let _ = std::io::copy(&mut reader, &mut std::io::sink());
        });
        let url = rx
            .recv_timeout(Duration::from_secs(40))
            .map_err(|_| "timeout")??;
        Ok((process, url))
    }

    pub fn alive(&mut self) -> bool {
        matches!(self.child.try_wait(), Ok(None))
    }
}

impl Drop for Runtime {
    fn drop(&mut self) {
        drop(self.child.stdin.take());
        for _ in 0..20 {
            if !self.alive() {
                return;
            }
            thread::sleep(Duration::from_millis(50));
        }
        let _ = self.child.kill();
        let _ = self.child.wait();
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn only_a_loopback_ticket_is_accepted() {
        assert_eq!(address(r#"{"error":"save"}"#), Err("save"));
        assert!(address(r#"{"port":80,"key":"evil/path"}"#).is_err());
        assert!(
            address(&format!(r#"{{"port":1234,"key":"{}"}}"#, "a".repeat(64)))
                .unwrap()
                .starts_with("http://127.0.0.1:1234/start/")
        );
    }
}
