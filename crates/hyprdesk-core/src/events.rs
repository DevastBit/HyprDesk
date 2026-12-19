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


#[derive(Debug, Clone, PartialEq, Eq)]
pub struct HyprlandEvent {
    pub name: String,
    pub payload: String,
}

impl HyprlandEvent {
    /// Parse the compositor event format: `event-name>>payload`.
    pub fn parse(line: &str) -> Option<Self> {
        let (name, payload) = line.split_once(">>")?;
        let name = name.trim();
        if name.is_empty() {
            return None;
        }
        Some(Self {
            name: name.to_owned(),
            payload: payload.to_owned(),
        })
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_event_name_and_payload() {
        let event = HyprlandEvent::parse("workspace>>2").unwrap();
        assert_eq!(event.name, "workspace");
        assert_eq!(event.payload, "2");
    }

    #[test]
    fn preserves_delimiters_inside_payload() {
        let event = HyprlandEvent::parse("windowtitle>>app>>window").unwrap();
        assert_eq!(event.payload, "app>>window");
    }

    #[test]
    fn rejects_missing_or_empty_event_names() {
        assert!(HyprlandEvent::parse("not-an-event").is_none());
        assert!(HyprlandEvent::parse(">>payload").is_none());
    }
}
