use crate::{HyprlandIpc, IpcError};
use std::{io::{BufRead, BufReader}, os::unix::net::UnixStream, path::PathBuf};
use thiserror::Error;

#[derive(Debug, Error)]
pub enum EventError {
    #[error(transparent)]
    Ipc(#[from] IpcError),
    #[error("event socket I/O failed: {0}")]
    Io(#[from] std::io::Error),
}

pub struct EventStream {
    reader: BufReader<UnixStream>,
}

impl EventStream {
    pub fn connect(ipc: &HyprlandIpc) -> Result<Self, EventError> {
        let stream = UnixStream::connect(ipc.session().socket_dir.join(".socket2.sock"))?;
        Ok(Self { reader: BufReader::new(stream) })
    }

    pub fn next_event(&mut self) -> Result<Option<String>, EventError> {
        let mut line = String::new();
        let count = self.reader.read_line(&mut line)?;
        if count == 0 { return Ok(None); }
        Ok(Some(line.trim_end().to_owned()))
    }
}
