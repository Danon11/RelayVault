use super::*;
use ort::{session::Session, value::Tensor};
use tokenizers::Tokenizer;
pub struct Encoder {
    session: Session,
    t: Tokenizer,
}
impl Encoder {
    pub fn load() -> Result<Self> {
        let root = home().join(".relayvault/encoder");
        let dll = env::current_exe()?.with_file_name("onnxruntime.dll");
        ort::init_from(dll)?.commit();
        let session = Session::builder()?
            .with_intra_threads(2)
            .map_err(|e| anyhow::anyhow!("{e}"))?
            .commit_from_file(root.join("verified.onnx"))?;
        let t = Tokenizer::from_file(root.join("tokenizer.json"))
            .map_err(|e| anyhow::anyhow!("{e}"))?;
        Ok(Self { session, t })
    }
    fn embed(&mut self, s: &str) -> Result<Vec<f32>> {
        let e = self
            .t
            .encode(cut(s, 1600), true)
            .map_err(|e| anyhow::anyhow!("{e}"))?;
        let mut ids = e.get_ids().iter().map(|i| *i as i64).collect::<Vec<_>>();
        if ids.len() > 128 {
            ids.truncate(127);
            ids.push(2)
        }
        let n = ids.len();
        let mut inputs = vec![
            ("input_ids", Tensor::from_array(([1, n], ids))?),
            (
                "attention_mask",
                Tensor::from_array(([1, n], vec![1i64; n]))?,
            ),
        ];
        if self
            .session
            .inputs()
            .iter()
            .any(|x| x.name() == "token_type_ids")
        {
            inputs.push((
                "token_type_ids",
                Tensor::from_array(([1, n], vec![0i64; n]))?,
            ))
        }
        let out = self.session.run(inputs)?;
        let (_, data) = out[0].try_extract_tensor::<f32>()?;
        let mut v = vec![0f32; 384];
        for a in data.chunks_exact(384) {
            for (x, y) in v.iter_mut().zip(a) {
                *x += y
            }
        }
        let norm = v.iter().map(|x| x * x).sum::<f32>().sqrt();
        ensure!(norm > 0., "empty embedding");
        for x in &mut v {
            *x /= norm
        }
        Ok(v)
    }
    pub fn tick(&mut self, d: &Db, index: bool) -> Result<()> {
        let mut stmt =
            d.prepare("select id,project,query from queries where result is null limit 8")?;
        for r in stmt.query_map([], |r| {
            Ok((
                r.get::<_, String>(0)?,
                r.get::<_, String>(1)?,
                r.get::<_, String>(2)?,
            ))
        })? {
            let (k, p, q) = r?;
            let v = self.embed(&q)?;
            let mut scores = vec![];
            let mut st=d.prepare("select n.id,v.embedding from notes n join vectors v on n.id=v.id where n.project=?")?;
            let mut rows = st.query([p])?;
            while let Some(row) = rows.next()? {
                let b = row.get_ref(1)?.as_blob()?;
                if b.len() != 1536 {
                    continue;
                }
                let score = b
                    .chunks_exact(4)
                    .zip(&v)
                    .map(|(x, y)| f32::from_le_bytes(x.try_into().unwrap()) * y)
                    .sum::<f32>();
                if score > 0.25 {
                    scores.push((score, row.get::<_, i64>(0)?));
                }
            }
            scores.sort_unstable_by(|a, b| b.0.total_cmp(&a.0));
            let ids = scores.iter().take(4).map(|x| x.1).collect::<Vec<_>>();
            d.execute(
                "update queries set result=? where id=?",
                params![json!(ids).to_string(), k],
            )?;
        }
        if index {
            let mut st=d.prepare("select n.id,coalesce(c.summary,n.body) from notes n left join cards c on n.id=c.id left join vectors v on n.id=v.id where v.id is null order by n.id desc limit 8")?;
            for row in st.query_map([], |r| Ok((r.get::<_, i64>(0)?, r.get::<_, String>(1)?)))? {
                let (i, b) = row?;
                let v = self
                    .embed(&b)?
                    .iter()
                    .flat_map(|x| x.to_le_bytes())
                    .collect::<Vec<_>>();
                d.execute(
                    "insert or replace into vectors select id,? from notes where id=?",
                    params![v, i],
                )?;
            }
        }
        Ok(())
    }
}
