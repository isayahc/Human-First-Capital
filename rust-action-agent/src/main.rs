use std::collections::{HashMap, HashSet};
use std::collections::hash_map::DefaultHasher;
use std::hash::{Hash, Hasher};

use anyhow::{Context, Result};
use chrono::Utc;
use clap::Parser;
use rusqlite::Connection;
use serde::Serialize;
use serde_json::Value;

#[derive(Parser, Debug)]
#[command(author, version, about = "Turns acquired VC intelligence into action recommendations.")]
struct Args {
    #[arg(long)]
    db: String,

    #[arg(long, default_value_t = 12)]
    limit: usize,
}

#[derive(Debug)]
struct AnalysisRow {
    id: String,
    title: String,
    data: Value,
}

#[derive(Debug)]
struct SourceEventRow {
    source: String,
    source_url: String,
    title: String,
    summary: String,
    score: i64,
    entities: Value,
    interpretation: Value,
}

#[derive(Clone, Debug, Serialize)]
struct Evidence {
    title: String,
    source: String,
    url: String,
    score: i64,
    summary: String,
}

#[derive(Clone, Debug, Serialize)]
struct RelatedPerson {
    id: String,
    name: String,
    role: String,
    organization: String,
    gravity: i64,
}

#[derive(Clone, Debug, Serialize)]
struct Action {
    id: String,
    action_type: String,
    priority: String,
    target_type: String,
    target_name: String,
    score: i64,
    rationale: String,
    next_action: String,
    evidence: Vec<Evidence>,
    related_people: Vec<RelatedPerson>,
    source_analysis_ids: Vec<String>,
    cluster_id: Option<String>,
}

#[derive(Default, Debug)]
struct PersonCandidate {
    id: String,
    name: String,
    role: String,
    organization: String,
    score: i64,
    source_analysis_ids: HashSet<String>,
    cluster_ids: HashSet<String>,
    cluster_labels: HashSet<String>,
    evidence: Vec<Evidence>,
    rationale_bits: Vec<String>,
}

#[derive(Serialize)]
struct AgentMetrics {
    analyses_scanned: usize,
    source_events_scanned: usize,
    clusters_scanned: usize,
    people_ranked: usize,
    actions_proposed: usize,
}

#[derive(Serialize)]
struct AgentOutput {
    kind: String,
    generated_at: String,
    executive_summary: String,
    actions: Vec<Action>,
    people_actions: Vec<Action>,
    cluster_actions: Vec<Action>,
    metrics: AgentMetrics,
}

fn main() -> Result<()> {
    let args = Args::parse();
    let conn = Connection::open(&args.db)
        .with_context(|| format!("could not open SQLite database at {}", args.db))?;

    let analyses = load_analyses(&conn, 80)?;
    let source_events = load_source_events(&conn, 120)?;
    let mut person_candidates: HashMap<String, PersonCandidate> = HashMap::new();
    let mut cluster_actions = Vec::new();
    let mut clusters_scanned = 0usize;

    for analysis in &analyses {
        if analysis.data.get("kind").and_then(Value::as_str) == Some("article_clusters") {
            let clusters = analysis
                .data
                .get("clusters")
                .and_then(Value::as_array)
                .cloned()
                .unwrap_or_default();
            clusters_scanned += clusters.len();
            for cluster in clusters {
                if let Some(action) = action_from_cluster(analysis, &cluster) {
                    cluster_actions.push(action);
                }
                ingest_cluster_people(analysis, &cluster, &mut person_candidates);
            }
            continue;
        }

        let articles = analysis
            .data
            .get("articles")
            .and_then(Value::as_array)
            .cloned()
            .unwrap_or_default();
        for article in articles {
            ingest_article_people(analysis, &article, &mut person_candidates);
        }
    }

    for event in &source_events {
        ingest_source_event_people(event, &mut person_candidates);
    }

    let mut people_actions = person_candidates
        .values()
        .filter_map(action_from_person)
        .collect::<Vec<_>>();
    people_actions.sort_by(|left, right| right.score.cmp(&left.score));
    people_actions.truncate(args.limit);

    cluster_actions.sort_by(|left, right| right.score.cmp(&left.score));
    cluster_actions.truncate(args.limit.min(6));

    let mut actions = people_actions.clone();
    actions.extend(cluster_actions.clone());
    actions.sort_by(|left, right| right.score.cmp(&left.score));
    actions.truncate(args.limit);

    if actions.is_empty() {
        actions.push(refresh_action());
    }

    let top_target = actions
        .first()
        .map(|action| action.target_name.clone())
        .unwrap_or_else(|| "no target".to_string());
    let output = AgentOutput {
        kind: "rust_actions".to_string(),
        generated_at: Utc::now().to_rfc3339(),
        executive_summary: format!(
            "Rust action agent scanned {} analyses, {} source events, and {} clusters. Top action target: {}.",
            analyses.len(),
            source_events.len(),
            clusters_scanned,
            top_target
        ),
        metrics: AgentMetrics {
            analyses_scanned: analyses.len(),
            source_events_scanned: source_events.len(),
            clusters_scanned,
            people_ranked: person_candidates.len(),
            actions_proposed: actions.len(),
        },
        actions,
        people_actions,
        cluster_actions,
    };

    println!("{}", serde_json::to_string_pretty(&output)?);
    Ok(())
}

fn load_analyses(conn: &Connection, limit: usize) -> Result<Vec<AnalysisRow>> {
    let mut stmt = conn.prepare(
        "SELECT id, created_at, title, data_json FROM analyses ORDER BY created_at DESC LIMIT ?",
    )?;
    let rows = stmt.query_map([limit as i64], |row| {
        let raw: String = row.get(3)?;
        let data = serde_json::from_str(&raw).unwrap_or(Value::Null);
        Ok(AnalysisRow {
            id: row.get(0)?,
            title: row.get(2)?,
            data,
        })
    })?;
    rows.collect::<rusqlite::Result<Vec<_>>>()
        .context("could not load analyses")
}

fn load_source_events(conn: &Connection, limit: usize) -> Result<Vec<SourceEventRow>> {
    let mut stmt = conn.prepare(
        "SELECT id, created_at, source, COALESCE(source_url, ''), title, summary, score, entities_json, interpretation_json, evidence_json
         FROM source_events ORDER BY created_at DESC LIMIT ?",
    )?;
    let rows = stmt.query_map([limit as i64], |row| {
        let entities: String = row.get(7)?;
        let interpretation: String = row.get(8)?;
        Ok(SourceEventRow {
            source: row.get(2)?,
            source_url: row.get(3)?,
            title: row.get(4)?,
            summary: row.get(5)?,
            score: row.get(6)?,
            entities: serde_json::from_str(&entities).unwrap_or(Value::Array(vec![])),
            interpretation: serde_json::from_str(&interpretation).unwrap_or(Value::Object(Default::default())),
        })
    })?;
    rows.collect::<rusqlite::Result<Vec<_>>>()
        .context("could not load source events")
}

fn action_from_cluster(analysis: &AnalysisRow, cluster: &Value) -> Option<Action> {
    let label = text(cluster, "label")?;
    let score = int(cluster, "score").unwrap_or(50);
    let cluster_id = text(cluster, "id");
    let article_count = int(cluster, "article_count").unwrap_or(0);
    let people_count = int(cluster, "people_count").unwrap_or(0);
    let summary = text(cluster, "summary").unwrap_or_default();
    let evidence = evidence_from_cluster(cluster);
    let related_people = cluster
        .get("people")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default()
        .into_iter()
        .take(5)
        .filter_map(|person| {
            let name = text(&person, "name")?;
            Some(RelatedPerson {
                id: text(&person, "id").unwrap_or_else(|| stable_id("person", &name)),
                name,
                role: text(&person, "role").unwrap_or_default(),
                organization: text(&person, "organization").unwrap_or_default(),
                gravity: int(&person, "gravity").unwrap_or(score),
            })
        })
        .collect::<Vec<_>>();

    let action_type = if score >= 82 {
        "investigate_cluster"
    } else {
        "watch_cluster"
    };
    Some(Action {
        id: stable_id("action", &format!("{}:{}:{}", action_type, label, analysis.id)),
        action_type: action_type.to_string(),
        priority: priority(score),
        target_type: "cluster".to_string(),
        target_name: label.clone(),
        score,
        rationale: format!(
            "{} is supported by {} articles and {} named people. {}",
            label, article_count, people_count, summary
        ),
        next_action: format!(
            "Open the {} cluster, review its strongest evidence, and decide which attached person gets a diligence conversation.",
            label
        ),
        evidence,
        related_people,
        source_analysis_ids: vec![analysis.id.clone()],
        cluster_id,
    })
}

fn ingest_cluster_people(
    analysis: &AnalysisRow,
    cluster: &Value,
    people: &mut HashMap<String, PersonCandidate>,
) {
    let label = text(cluster, "label").unwrap_or_else(|| "Unlabeled cluster".to_string());
    let cluster_id = text(cluster, "id").unwrap_or_else(|| stable_id("cluster", &label));
    let cluster_score = int(cluster, "score").unwrap_or(50);
    let evidence = evidence_from_cluster(cluster);
    for person in cluster
        .get("people")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default()
    {
        let Some(name) = text(&person, "name") else {
            continue;
        };
        let id = text(&person, "id").unwrap_or_else(|| stable_id("person", &name));
        let candidate = people.entry(id.clone()).or_insert_with(|| PersonCandidate {
            id,
            name: name.clone(),
            role: text(&person, "role").unwrap_or_default(),
            organization: text(&person, "organization").unwrap_or_default(),
            score: 0,
            ..Default::default()
        });
        candidate.role = first_non_empty(&candidate.role, text(&person, "role").unwrap_or_default());
        candidate.organization = first_non_empty(
            &candidate.organization,
            text(&person, "organization").unwrap_or_default(),
        );
        candidate.score = candidate.score.max(int(&person, "gravity").unwrap_or(cluster_score));
        candidate.source_analysis_ids.insert(analysis.id.clone());
        candidate.cluster_ids.insert(cluster_id.clone());
        candidate.cluster_labels.insert(label.clone());
        candidate.rationale_bits.push(format!("attached to {}", label));
        add_evidence(&mut candidate.evidence, evidence.clone());
    }
}

fn ingest_article_people(
    analysis: &AnalysisRow,
    article: &Value,
    people: &mut HashMap<String, PersonCandidate>,
) {
    let article_score = int(article, "impact_score").or_else(|| int(article, "score")).unwrap_or(50);
    let evidence = Evidence {
        title: text(article, "title").unwrap_or_else(|| analysis.title.clone()),
        source: text(article, "source").unwrap_or_else(|| analysis.title.clone()),
        url: text(article, "url").unwrap_or_default(),
        score: article_score,
        summary: text(article, "summary")
            .or_else(|| text(article, "why_it_matters"))
            .unwrap_or_default(),
    };

    for person in article
        .get("people")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default()
    {
        let Some(name) = text(&person, "name") else {
            continue;
        };
        let id = stable_id("person", &name);
        let candidate = people.entry(id.clone()).or_insert_with(|| PersonCandidate {
            id,
            name: name.clone(),
            role: text(&person, "role").unwrap_or_default(),
            organization: text(&person, "organization").unwrap_or_default(),
            score: 0,
            ..Default::default()
        });
        candidate.score = candidate.score.max(article_score);
        candidate.source_analysis_ids.insert(analysis.id.clone());
        candidate.rationale_bits.push(
            text(&person, "gravity_signal")
                .or_else(|| text(&person, "reason_mentioned"))
                .unwrap_or_else(|| "named in high-signal article".to_string()),
        );
        add_evidence(&mut candidate.evidence, vec![evidence.clone()]);
    }
}

fn ingest_source_event_people(
    event: &SourceEventRow,
    people: &mut HashMap<String, PersonCandidate>,
) {
    let evidence = Evidence {
        title: event.title.clone(),
        source: event.source.clone(),
        url: event.source_url.clone(),
        score: event.score,
        summary: event.summary.clone(),
    };
    for entity in event
        .entities
        .as_array()
        .cloned()
        .unwrap_or_default()
        .into_iter()
        .filter(|entity| text(entity, "type").as_deref() == Some("person"))
    {
        let Some(name) = text(&entity, "name") else {
            continue;
        };
        let id = text(&entity, "id").unwrap_or_else(|| stable_id("person", &name));
        let candidate = people.entry(id.clone()).or_insert_with(|| PersonCandidate {
            id,
            name: name.clone(),
            role: text(&entity, "role").unwrap_or_default(),
            organization: text(&entity, "organization").unwrap_or_default(),
            score: 0,
            ..Default::default()
        });
        candidate.score = candidate.score.max(event.score);
        candidate.rationale_bits.push(
            event
                .interpretation
                .get("why_vc_cares")
                .and_then(Value::as_str)
                .unwrap_or("named in source-event feed")
                .to_string(),
        );
        add_evidence(&mut candidate.evidence, vec![evidence.clone()]);
    }
}

fn action_from_person(candidate: &PersonCandidate) -> Option<Action> {
    if candidate.name.trim().is_empty() || candidate.score < 55 {
        return None;
    }
    let cluster_labels = sorted_set(&candidate.cluster_labels);
    let source_analysis_ids = sorted_set(&candidate.source_analysis_ids);
    let action_type = if candidate.score >= 82 {
        "reach_out"
    } else {
        "investigate_person"
    };
    let mut rationale = if cluster_labels.is_empty() {
        format!("{} appears in the acquired source/event memory.", candidate.name)
    } else {
        format!(
            "{} is connected to high-gravity themes: {}.",
            candidate.name,
            cluster_labels.join(", ")
        )
    };
    let bits = candidate
        .rationale_bits
        .iter()
        .take(3)
        .cloned()
        .collect::<Vec<_>>();
    if !bits.is_empty() {
        rationale.push(' ');
        rationale.push_str(&bits.join(" "));
    }
    Some(Action {
        id: stable_id("action", &format!("{}:{}", action_type, candidate.id)),
        action_type: action_type.to_string(),
        priority: priority(candidate.score),
        target_type: "person".to_string(),
        target_name: candidate.name.clone(),
        score: candidate.score.min(100),
        rationale,
        next_action: if action_type == "reach_out" {
            format!(
                "Find a warm path to {} and ask about the concrete demand signal behind {}.",
                candidate.name,
                cluster_labels.first().cloned().unwrap_or_else(|| "their current work".to_string())
            )
        } else {
            format!("Attach more evidence to {} before outreach.", candidate.name)
        },
        evidence: candidate.evidence.iter().take(5).cloned().collect(),
        related_people: vec![RelatedPerson {
            id: candidate.id.clone(),
            name: candidate.name.clone(),
            role: candidate.role.clone(),
            organization: candidate.organization.clone(),
            gravity: candidate.score,
        }],
        source_analysis_ids,
        cluster_id: sorted_set(&candidate.cluster_ids).first().cloned(),
    })
}

fn refresh_action() -> Action {
    Action {
        id: stable_id("action", "refresh_acquisition"),
        action_type: "refresh_acquisition".to_string(),
        priority: "medium".to_string(),
        target_type: "system".to_string(),
        target_name: "Data acquisition service".to_string(),
        score: 60,
        rationale: "No strong action target was available from acquired memory.".to_string(),
        next_action: "Run live ingest, then recluster articles before asking the Rust action agent again.".to_string(),
        evidence: vec![],
        related_people: vec![],
        source_analysis_ids: vec![],
        cluster_id: None,
    }
}

fn evidence_from_cluster(cluster: &Value) -> Vec<Evidence> {
    cluster
        .get("evidence")
        .and_then(Value::as_array)
        .cloned()
        .unwrap_or_default()
        .into_iter()
        .take(5)
        .map(|item| Evidence {
            title: text(&item, "title").unwrap_or_default(),
            source: text(&item, "source").unwrap_or_default(),
            url: text(&item, "url").unwrap_or_default(),
            score: int(&item, "score").unwrap_or_else(|| int(cluster, "score").unwrap_or(50)),
            summary: text(&item, "summary").unwrap_or_default(),
        })
        .collect()
}

fn add_evidence(target: &mut Vec<Evidence>, incoming: Vec<Evidence>) {
    let mut seen = target
        .iter()
        .map(|item| format!("{}|{}", item.title, item.url))
        .collect::<HashSet<_>>();
    for item in incoming {
        let key = format!("{}|{}", item.title, item.url);
        if !seen.insert(key) {
            continue;
        }
        target.push(item);
    }
    target.sort_by(|left, right| right.score.cmp(&left.score));
    target.truncate(8);
}

fn text(value: &Value, key: &str) -> Option<String> {
    value
        .get(key)
        .and_then(Value::as_str)
        .map(str::trim)
        .filter(|text| !text.is_empty())
        .map(ToString::to_string)
}

fn int(value: &Value, key: &str) -> Option<i64> {
    value.get(key).and_then(Value::as_i64)
}

fn priority(score: i64) -> String {
    if score >= 85 {
        "high"
    } else if score >= 70 {
        "medium"
    } else {
        "low"
    }
    .to_string()
}

fn stable_id(prefix: &str, value: &str) -> String {
    let mut hasher = DefaultHasher::new();
    value.to_lowercase().hash(&mut hasher);
    format!("{}_{}", prefix, hasher.finish())
}

fn first_non_empty(left: &str, right: String) -> String {
    if left.trim().is_empty() {
        right
    } else {
        left.to_string()
    }
}

fn sorted_set(values: &HashSet<String>) -> Vec<String> {
    let mut items = values.iter().cloned().collect::<Vec<_>>();
    items.sort();
    items
}
