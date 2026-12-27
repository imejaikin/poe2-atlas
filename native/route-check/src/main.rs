//! Independent dynamic programme over the feasible subset DAG.
//! Reads costs, thresholds already applied as exclusions, and three objectives.
//! Never receives a build, names, item text, or the Python planner's answer.
use serde_json::{json, Value};
use std::io::{self, Read};

type Result<T> = std::result::Result<T, &'static str>;

#[derive(Debug)]
struct State {
    cost: u64,
    gold: u64,
    values: [f64; 3],
}

fn uint(v: &Value) -> Result<u64> {
    v.as_u64().ok_or("integer required")
}

fn solve(input: &Value) -> Result<Vec<Value>> {
    let prices = input["prices"].as_array().ok_or("prices")?;
    if !(1..=4).contains(&prices.len()) {
        return Err("candidate count");
    }
    let budget = uint(&input["budget"])?;
    let gold = uint(&input["gold"])?;
    let values = input["scores"].as_array().ok_or("scores")?;
    if values.len() != 1 << prices.len() || values[0].is_null() {
        return Err("incomplete table");
    }
    let mut states = Vec::new();
    for (mask, scores) in values.iter().enumerate() {
        if scores.is_null() {
            states.push(None);
            continue;
        }
        let mut s = State {
            cost: 0,
            gold: 0,
            values: [0.0; 3],
        };
        for (i, p) in prices.iter().enumerate() {
            if mask & (1 << i) != 0 {
                s.cost = s.cost.checked_add(uint(&p[0])?).ok_or("cost")?;
                s.gold = s.gold.checked_add(uint(&p[1])?).ok_or("gold")?;
            }
        }
        for i in 0..3 {
            s.values[i] = scores[i]
                .as_f64()
                .filter(|x| x.is_finite())
                .ok_or("score")?;
        }
        states.push(Some(s));
    }
    let mut routes = vec![];
    for goal in 0..3 {
        let state = |mask: usize| states[mask].as_ref().unwrap();
        let score = |mask: &usize| state(*mask).values[goal];
        // For each mask retain the best reachable prefix, breaking ties by mask sequence.
        let mut best = vec![vec![0usize]];
        for (mask, s) in states.iter().enumerate().skip(1) {
            if s.is_none() {
                continue;
            }
            let prefix = best
                .iter()
                .filter(|p| {
                    let prev = *p.last().unwrap();
                    prev & mask == prev && (mask ^ prev).count_ones() == 1
                })
                .max_by(|a, b| {
                    a.iter()
                        .map(score)
                        .partial_cmp(b.iter().map(score))
                        .unwrap()
                        .then_with(|| b.cmp(a))
                });
            if let Some(p) = prefix {
                let mut path = p.clone();
                path.push(mask);
                best.push(path);
            }
        }
        for cap in [budget / 2, budget, budget.checked_mul(2).ok_or("budget")?] {
            let end = |p: &Vec<usize>| state(*p.last().unwrap());
            let winner = best
                .iter()
                .filter(|p| end(p).cost <= cap && end(p).gold <= gold)
                .max_by(|a, b| {
                    let (x, y) = (end(a), end(b));
                    x.values[goal]
                        .partial_cmp(&y.values[goal])
                        .unwrap()
                        .then_with(|| (y.cost, y.gold, b.len()).cmp(&(x.cost, x.gold, a.len())))
                        .then_with(|| {
                            a.iter()
                                .map(score)
                                .partial_cmp(b.iter().map(score))
                                .unwrap()
                        })
                        .then_with(|| b.cmp(a))
                })
                .ok_or("no baseline")?;
            routes.push(json!([cap, winner, end(winner).cost, end(winner).gold]));
        }
    }
    Ok(routes)
}

fn main() -> Result<()> {
    let mut buf = vec![];
    io::stdin()
        .take(16385)
        .read_to_end(&mut buf)
        .map_err(|_| "stdin")?;
    if buf.len() > 16384 {
        return Err("input too large");
    }
    let data: Value = serde_json::from_slice(&buf).map_err(|_| "invalid JSON")?;
    println!("{}", json!(solve(&data)?));
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn constraints_and_order() {
        let mut input = json!({"prices":[[100,1],[200,0]],"budget":300,"gold":1,
            "scores":[[1,2,3],null,[2,2,3],[5,1,6]]});
        let r = solve(&input).unwrap();
        assert_eq!(r[0], json!([150, [0], 0, 0]));
        assert_eq!(r[1], json!([300, [0, 2, 3], 300, 1]));
        assert_eq!(r[4][1], json!([0]));
        input["gold"] = json!(0);
        assert_eq!(solve(&input).unwrap()[7][1], json!([0]));
        input["scores"][2] = Value::Null;
        assert_eq!(solve(&input).unwrap()[1][1], json!([0]));
        input["scores"][0] = Value::Null;
        assert!(solve(&input).is_err());
    }
}
