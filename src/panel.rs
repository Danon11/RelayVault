use super::*;
use std::net::{TcpListener, TcpStream};
fn rows(d: &Db, sql: &str) -> Result<V> {
    let mut s = d.prepare(sql)?;
    let n = s.column_count();
    let records = s
        .query_map([], |r| {
            Ok((0..n)
                .map(|i| match r.get_ref(i).unwrap() {
                    rusqlite::types::ValueRef::Integer(i) => json!(i),
                    rusqlite::types::ValueRef::Real(x) => json!(x),
                    rusqlite::types::ValueRef::Text(b) => json!(String::from_utf8_lossy(b)),
                    _ => V::Null,
                })
                .collect::<Vec<_>>())
        })?
        .collect::<rusqlite::Result<Vec<_>>>()?;
    Ok(json!(records))
}
fn respond(mut s: TcpStream, d: &Db, base: &str, host: &str) -> Result<()> {
    s.set_read_timeout(Some(Duration::from_secs(2)))?;
    let mut buf = String::new();
    let mut reader = io::BufReader::new((&s).take(8192));
    reader.read_line(&mut buf)?;
    let mut split = buf.split_whitespace();
    let method = split.next().unwrap_or("");
    let uri = split.next().unwrap_or("");
    let mut valid = false;
    let mut origin = false;
    loop {
        let mut h = String::new();
        if reader.read_line(&mut h)? == 0 || h == "\r\n" {
            break;
        }
        let l = h.trim().to_ascii_lowercase();
        valid |= l == format!("host: {host}");
        origin |= l == format!("origin: http://{host}");
    }
    ensure!(valid && uri.starts_with(base), "Invalid request");
    let route = &uri[base.len()..];
    let (content, data) = if route.is_empty() && method == "GET" {
        ("text/html", include_str!("panel.html").to_string())
    } else {
        if method == "POST" && origin {
            match route {
                "pause" => put(d, "pause", if get(d, "pause") == "1" { 0 } else { 1 })?,
                x if x.starts_with("limit/") => {
                    let v: f64 = x[6..].parse()?;
                    ensure!((0.0..=1.0).contains(&v), "Invalid budget");
                    put(d, "limit", v)?
                }
                _ => bail!("No route"),
            }
        } else {
            ensure!(method == "GET" && route == "state", "Invalid method")
        }
        ("application/json",json!({"notes":rows(d,"select id,created,source,project,body,summary from (select n.id,n.created,n.source,n.project,n.body,c.summary from notes n left join cards c on n.id=c.id order by n.id desc limit 300)")?,
"files":rows(d,"select project,path,symbols from files order by modified desc limit 300")?,"calls":rows(d,"select datetime(ts,'unixepoch'),status,pin,pout,round(dollars,6) from calls order by id desc limit 100")?,
"events":rows(d,"select client,datetime(seen,'unixepoch','localtime'),event from events")?,
"stats":rows(d,"select (select count(*) from notes),(select count(*) from cards),(select count(*) from jobs where tries<3),(select count(*) from jobs where tries>=3),(select count(*) from files),round(coalesce(sum(dollars),0),6) from calls where ts>=unixepoch('now','start of day')")?,
"pause":get(d,"pause")=="1","limit":get(d,"limit"),"encoder":get(d,"encoder"),"live":now() as f64-get(d,"heartbeat").parse::<f64>().unwrap_or_default()<6.}).to_string())
    };
    write!(
        s,
        "HTTP/1.1 200 OK\r\nContent-Type: {content}; charset=utf-8\r\nContent-Length: {}\r\nCache-Control: no-store\r\nReferrer-Policy: no-referrer\r\nContent-Security-Policy: default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'\r\nConnection: close\r\n\r\n{data}",
        data.len()
    )?;
    Ok(())
}
pub fn run(d: &Db) -> Result<()> {
    let listener = TcpListener::bind("127.0.0.1:0")?;
    let host = listener.local_addr()?.to_string();
    let token: String = d.query_row("select lower(hex(randomblob(24)))", [], |r| r.get(0))?;
    let base = format!("/{token}/");
    let url = format!("http://{host}{base}");
    if env::var_os("RELAY_TEST_PANEL").is_some() {
        println!("{url}")
    } else {
        Command::new("rundll32.exe")
            .args(["url.dll,FileProtocolHandler", &url])
            .spawn()?;
    }
    listener.set_nonblocking(true)?;
    let mut last = now();
    while now() - last < 600 {
        match listener.accept() {
            Ok((s, _)) => {
                if respond(s, d, &base, &host).is_ok() {
                    last = now()
                }
            }
            Err(_) => sleep(Duration::from_millis(100)),
        }
    }
    Ok(())
}
