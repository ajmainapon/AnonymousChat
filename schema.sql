PRAGMA foreign_keys = ON;
BEGIN IMMEDIATE;

CREATE TABLE person (
  uid TEXT PRIMARY KEY NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('ok','hold','banned','erasing')),
  adult_until INTEGER NOT NULL DEFAULT 0,
  uni_until INTEGER NOT NULL DEFAULT 0,
  rules_version TEXT NOT NULL DEFAULT '',
  learn_since INTEGER, graph_since INTEGER,
  created_at INTEGER NOT NULL, last_seen INTEGER NOT NULL,
  CHECK(graph_since IS NULL OR learn_since IS NOT NULL)
);

CREATE TABLE login (
  issuer TEXT NOT NULL, subject_ref TEXT NOT NULL,
  uid TEXT NOT NULL UNIQUE REFERENCES person,
  PRIMARY KEY(issuer,subject_ref)
);

CREATE TABLE session (
  token_digest TEXT PRIMARY KEY NOT NULL, uid TEXT NOT NULL REFERENCES person,
  expires_at INTEGER NOT NULL, revoked_at INTEGER
);
CREATE INDEX session_owner ON session(uid);

CREATE TABLE proof (
  nonce_digest TEXT PRIMARY KEY NOT NULL, uid TEXT NOT NULL REFERENCES person,
  purpose TEXT NOT NULL CHECK(purpose IN ('adult','uni','login')),
  expires_at INTEGER NOT NULL, consumed_at INTEGER,
  receipt_digest TEXT UNIQUE
);

CREATE TABLE search (
  sid TEXT PRIMARY KEY NOT NULL, uid TEXT NOT NULL REFERENCES person,
  request_id TEXT NOT NULL, visit_id TEXT NOT NULL,
  stage TEXT NOT NULL CHECK(stage IN ('uni','work','finding','any')),
  topic TEXT NOT NULL CHECK(topic IN ('future','fun','ideas','any')),
  mode TEXT NOT NULL CHECK(mode IN ('next','more','different')),
  languages INTEGER NOT NULL CHECK(languages BETWEEN 1 AND 3),
  stages INTEGER NOT NULL CHECK(stages BETWEEN 1 AND 15),
  strict INTEGER NOT NULL CHECK(strict IN (0,1)),
  status TEXT NOT NULL CHECK(status IN ('queued','held','paired','closed')),
  queued_at INTEGER NOT NULL, lease_until INTEGER NOT NULL,
  finished_at INTEGER, outcome TEXT, policy TEXT NOT NULL,
  UNIQUE(uid,request_id), UNIQUE(sid,uid),
  CHECK(strict=0 OR (stage='uni' AND (stages & 1)=1)),
  CHECK((status='closed')=(finished_at IS NOT NULL))
);
CREATE UNIQUE INDEX active_search ON search(uid) WHERE status <> 'closed';
CREATE INDEX queue_order ON search(queued_at,sid) WHERE status='queued';

CREATE TABLE room (
  rid TEXT PRIMARY KEY NOT NULL,
  phase TEXT NOT NULL CHECK(phase IN ('held','live','closed')),
  reserved_at INTEGER NOT NULL, deadline INTEGER NOT NULL,
  live_at INTEGER, ended_at INTEGER, reason TEXT,
  CHECK((phase='closed')=(ended_at IS NOT NULL)),
  CHECK(phase<>'live' OR live_at IS NOT NULL)
);

CREATE TABLE seat (
  rid TEXT NOT NULL REFERENCES room, slot INTEGER NOT NULL CHECK(slot IN (1,2)),
  uid TEXT NOT NULL, sid TEXT NOT NULL, ready_at INTEGER, released_at INTEGER,
  PRIMARY KEY(rid,slot), UNIQUE(rid,uid),
  FOREIGN KEY(sid,uid) REFERENCES search(sid,uid)
);
CREATE UNIQUE INDEX active_seat ON seat(uid) WHERE released_at IS NULL;
CREATE INDEX seat_search ON seat(sid);

CREATE TRIGGER two_ready BEFORE UPDATE OF phase ON room
WHEN NEW.phase='live' AND (OLD.phase<>'held' OR
  (SELECT count(*) FROM seat WHERE rid=NEW.rid AND ready_at IS NOT NULL
     AND released_at IS NULL)<>2)
BEGIN SELECT RAISE(ABORT,'two ready seats required'); END;

CREATE TABLE rating (
  rid TEXT NOT NULL, uid TEXT NOT NULL, good INTEGER NOT NULL CHECK(good IN (0,1)),
  created_at INTEGER NOT NULL, PRIMARY KEY(rid,uid),
  FOREIGN KEY(rid,uid) REFERENCES seat(rid,uid)
);

CREATE TABLE avoid (
  source TEXT NOT NULL REFERENCES person, target TEXT NOT NULL REFERENCES person,
  reason TEXT NOT NULL CHECK(reason IN ('block','recent')),
  until_at INTEGER, CHECK(source<>target),
  CHECK(reason<>'recent' OR until_at IS NOT NULL),
  PRIMARY KEY(source,target,reason)
);
CREATE INDEX avoid_in ON avoid(target,source);

CREATE TABLE safety_case (
  cid TEXT PRIMARY KEY NOT NULL, reported_at INTEGER NOT NULL,
  case_room_ref TEXT NOT NULL, reporter_ref TEXT NOT NULL, subject_ref TEXT NOT NULL,
  category TEXT NOT NULL, severity INTEGER NOT NULL CHECK(severity BETWEEN 0 AND 3),
  evidence_ref TEXT, owner_ref TEXT, review_by INTEGER NOT NULL,
  state TEXT NOT NULL CHECK(state IN ('open','assigned','resolved','appeal')),
  purge_at INTEGER NOT NULL, hold_review_at INTEGER,
  UNIQUE(case_room_ref,reporter_ref,category)
);
CREATE INDEX triage ON safety_case(state,severity,review_by);

CREATE TABLE audit (
  event_id TEXT PRIMARY KEY NOT NULL, at INTEGER NOT NULL,
  operator_ref TEXT NOT NULL, object_ref TEXT NOT NULL,
  action TEXT NOT NULL, reason_code TEXT NOT NULL
);

CREATE TABLE receipt (
  uid TEXT NOT NULL REFERENCES person, request_id TEXT NOT NULL,
  operation TEXT NOT NULL, resource_ref TEXT, result_code TEXT NOT NULL,
  until_at INTEGER NOT NULL, PRIMARY KEY(uid,request_id)
);

CREATE TABLE notice (
  nid TEXT PRIMARY KEY NOT NULL, uid TEXT NOT NULL REFERENCES person,
  kind TEXT NOT NULL, resource_ref TEXT NOT NULL,
  created_at INTEGER NOT NULL, sent_at INTEGER, expires_at INTEGER NOT NULL
);
CREATE INDEX pending_notices ON notice(created_at) WHERE sent_at IS NULL;

PRAGMA user_version=1;
COMMIT;
