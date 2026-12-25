//! Client for the booking part of the Zimun API. Server-side only: it holds a client secret.

use std::fmt;
use std::time::{Duration, Instant};

use serde::{de::DeserializeOwned, Deserialize};
use serde_json::{json, Map, Value};

#[derive(Debug)]
pub enum Error {
    /// The API refused the request.
    Api { status: u16, detail: Value, code: Option<String> },
    /// No usable answer arrived.
    Transport(String),
}

impl fmt::Display for Error {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Error::Api { status, detail, .. } => write!(f, "{status}: {detail}"),
            Error::Transport(message) => f.write_str(message),
        }
    }
}

impl std::error::Error for Error {}

pub type Result<T> = std::result::Result<T, Error>;

#[derive(Debug, Deserialize)]
pub struct Organization {
    pub id: String,
    pub name: Option<String>,
    pub timezone: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct Service {
    pub id: String,
    pub name: Option<String>,
    pub duration: Option<u32>,
    pub location_ids: Option<Vec<String>>,
    pub price_cents: Option<i64>,
    pub price_state: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct Location {
    pub id: String,
    pub name: Option<String>,
    pub timezone: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct Slot {
    pub start_time: String,
    pub end_time: String,
    pub blocking_end_time: String,
}

#[derive(Debug, Deserialize)]
pub struct Availability {
    pub slots: Vec<Slot>,
    pub location_id: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct Reservation {
    pub kind: Option<String>,
    pub contract: Option<String>,
    pub notice: Option<String>,
    pub price_cents: Option<i64>,
    pub currency: Option<String>,
    pub price_label: Option<String>,
}

#[derive(Debug, Deserialize)]
pub struct Hold {
    pub hold_id: String,
    pub expires_at: String,
    pub appointment_id: String,
    #[serde(flatten)]
    pub reservation: Reservation,
}

#[derive(Debug, Deserialize)]
pub struct Booking {
    pub status: String,
    pub appointment_id: String,
    pub booking_id: String,
    #[serde(flatten)]
    pub reservation: Reservation,
}

#[derive(Debug, Deserialize)]
pub struct Appointment {
    pub id: String,
    pub booking_id: Option<String>,
    pub status: Option<String>,
    pub start_time: Option<String>,
    pub end_time: Option<String>,
    pub blocking_end_time: Option<String>,
}

#[derive(Deserialize)]
struct Page<T> {
    items: Vec<T>,
    next_page_token: Option<String>,
}

#[derive(Deserialize)]
struct Token {
    access_token: String,
    expires_in: u64,
}

pub struct Client {
    agent: ureq::Agent,
    basic: String,
    base: String,
    scope: Option<String>,
    token: Option<(String, Instant)>,
}

impl Client {
    pub fn new(client_id: &str, client_secret: &str) -> Self {
        Self::with_base_url(client_id, client_secret, "https://api.zimun.online")
    }

    pub fn with_base_url(client_id: &str, client_secret: &str, base_url: &str) -> Self {
        Client {
            agent: ureq::AgentBuilder::new().timeout(Duration::from_secs(30)).build(),
            basic: base64(format!("{client_id}:{client_secret}").as_bytes()),
            base: base_url.trim_end_matches('/').to_string(),
            scope: None,
            token: None,
        }
    }

    /// Ask for fewer scopes than the API client holds (space separated).
    pub fn scope(mut self, scope: &str) -> Self {
        self.scope = Some(scope.to_string());
        self
    }

    pub fn organization(&mut self) -> Result<Organization> {
        parse(self.call("GET", "/organizations/me", &[], None, None)?)
    }

    pub fn services(&mut self) -> Result<Vec<Service>> {
        self.pages("/services")
    }

    pub fn locations(&mut self) -> Result<Vec<Location>> {
        self.pages("/locations")
    }

    pub fn availability(&mut self, service_id: &str, date: &str, location_id: Option<&str>,
                        max_slots: Option<u32>) -> Result<Availability> {
        let max = max_slots.map(|n| n.to_string());
        let mut query = vec![("service_id", service_id), ("date", date)];
        if let Some(location) = location_id {
            query.push(("location_id", location));
        }
        if let Some(max) = max.as_deref() {
            query.push(("max_slots", max));
        }
        parse(self.call("GET", "/availability", &query, None, None)?)
    }

    pub fn hold(&mut self, service_id: &str, appointment_time: &str, location_id: Option<&str>,
                idempotency_key: Option<&str>) -> Result<Hold> {
        let body = json!({"service_id": service_id, "appointment_time": appointment_time, "location_id": location_id});
        self.write("/appointments/hold", body, idempotency_key)
    }

    pub fn release_hold(&mut self, hold_id: &str) -> Result<()> {
        if hold_id.is_empty() || !hold_id.chars().all(|c| c.is_ascii_alphanumeric() || c == '-' || c == '_') {
            return Err(Error::Transport("invalid hold id".into()));
        }
        self.call("DELETE", &format!("/holds/{hold_id}"), &[], None, None)?;
        Ok(())
    }

    pub fn confirm(&mut self, hold_id: &str, contact_email: &str, contact_name: Option<&str>,
                   contact_phone_number: Option<&str>, idempotency_key: Option<&str>) -> Result<Booking> {
        let body = json!({"hold_id": hold_id, "contact_email": contact_email,
                          "contact_name": contact_name, "contact_phone_number": contact_phone_number});
        self.write("/appointments/confirm", body, idempotency_key)
    }

    pub fn reschedule(&mut self, booking_id: &str, start_time: &str,
                      idempotency_key: Option<&str>) -> Result<Appointment> {
        let body = json!({"booking_id": booking_id, "start_time": start_time});
        self.write("/appointments/reschedule", body, idempotency_key)
    }

    pub fn cancel(&mut self, booking_id: &str, idempotency_key: Option<&str>) -> Result<Appointment> {
        self.write("/appointments/cancel", json!({"booking_id": booking_id}), idempotency_key)
    }

    fn pages<T: DeserializeOwned>(&mut self, path: &str) -> Result<Vec<T>> {
        let mut items = Vec::new();
        let mut token: Option<String> = None;
        loop {
            let mut query = vec![("page_size", "200")];
            if let Some(t) = token.as_deref() {
                query.push(("page_token", t));
            }
            let page: Page<T> = parse(self.call("GET", path, &query, None, None)?)?;
            items.extend(page.items);
            match page.next_page_token {
                Some(next) if !next.is_empty() => token = Some(next),
                _ => return Ok(items),
            }
        }
    }

    fn write<T: DeserializeOwned>(&mut self, path: &str, body: Value, key: Option<&str>) -> Result<T> {
        let body: Map<String, Value> = match body {
            Value::Object(map) => map.into_iter().filter(|(_, v)| !v.is_null()).collect(),
            _ => Map::new(),
        };
        let key = key.map(str::to_string).unwrap_or_else(|| uuid::Uuid::new_v4().to_string());
        parse(self.call("POST", path, &[], Some(Value::Object(body)), Some(&key))?)
    }

    fn access_token(&mut self) -> Result<String> {
        if let Some((token, expires)) = &self.token {
            if Instant::now() < *expires {
                return Ok(token.clone());
            }
        }
        let mut form = vec![("grant_type", "client_credentials")];
        if let Some(scope) = self.scope.as_deref() {
            form.push(("scope", scope));
        }
        let answer = self
            .agent
            .post(&format!("{}/oauth/token", self.base))
            .set("Authorization", &format!("Basic {}", self.basic))
            .send_form(&form);
        let token: Token = parse(read(answer)?)?;
        let expires = Instant::now() + Duration::from_secs(token.expires_in.saturating_sub(60));
        self.token = Some((token.access_token.clone(), expires));
        Ok(token.access_token)
    }

    fn call(&mut self, method: &str, path: &str, query: &[(&str, &str)], body: Option<Value>,
            key: Option<&str>) -> Result<Value> {
        let url = format!("{}/api/v1{path}", self.base);
        let mut renewed = false;
        let mut waited = false;
        loop {
            let token = self.access_token()?;
            let mut request = self.agent.request(method, &url).set("Authorization", &format!("Bearer {token}"));
            for (name, value) in query {
                request = request.query(name, value);
            }
            if let Some(key) = key {
                request = request.set("Idempotency-Key", key);
            }
            let answer = match &body {
                Some(body) => request.send_json(body.clone()),
                None => request.call(),
            };
            match read(answer) {
                Err(Error::Api { status: 401, .. }) if !renewed => {
                    renewed = true;
                    self.token = None;
                }
                Err(Error::Api { status: 503, .. }) if key.is_some() && !waited => {
                    waited = true; // the API asks for a retry; the same key makes it safe
                    std::thread::sleep(Duration::from_secs(1));
                }
                other => return other,
            }
        }
    }
}

/// Standard base64 with padding, for the Basic authorization header.
fn base64(input: &[u8]) -> String {
    const ALPHABET: &[u8; 64] = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
    let mut out = String::with_capacity(input.len().div_ceil(3) * 4);
    for chunk in input.chunks(3) {
        let n = chunk.iter().enumerate().fold(0u32, |n, (i, &byte)| n | u32::from(byte) << (16 - 8 * i));
        for i in 0..4 {
            out.push(if i <= chunk.len() { ALPHABET[(n >> (18 - 6 * i) & 63) as usize] as char } else { '=' });
        }
    }
    out
}

fn read(answer: std::result::Result<ureq::Response, ureq::Error>) -> Result<Value> {
    match answer {
        Ok(response) => {
            let text = response.into_string().map_err(|e| Error::Transport(e.to_string()))?;
            if text.is_empty() {
                return Ok(Value::Null);
            }
            serde_json::from_str(&text).map_err(|e| Error::Transport(e.to_string()))
        }
        Err(ureq::Error::Status(status, response)) => {
            let payload: Value = response.into_json().unwrap_or(Value::Null);
            let detail = ["detail", "error_description", "error"]
                .iter()
                .find_map(|name| payload.get(name))
                .cloned()
                .unwrap_or(Value::Null);
            let code = payload.get("code").or_else(|| payload.get("error")).and_then(Value::as_str).map(str::to_string);
            Err(Error::Api { status, detail, code })
        }
        Err(error) => Err(Error::Transport(error.to_string())),
    }
}

fn parse<T: DeserializeOwned>(value: Value) -> Result<T> {
    serde_json::from_value(value).map_err(|e| Error::Transport(e.to_string()))
}

#[cfg(test)]
mod tests {
    // RFC 4648 section 10
    #[test]
    fn base64_matches_the_rfc() {
        for (input, expected) in [("", ""), ("f", "Zg=="), ("fo", "Zm8="), ("foo", "Zm9v"), ("foobar", "Zm9vYmFy")] {
            assert_eq!(super::base64(input.as_bytes()), expected);
        }
    }
}
