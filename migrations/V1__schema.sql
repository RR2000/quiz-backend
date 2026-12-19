-- quiz: people (from Zitadel), sessions, quizzes with their questions and answers, error reports.
-- Questions are not stored: an item id rebuilds a generated question (generator, version, difficulty, seed) or points
-- to the written bank in the backend image.

CREATE TABLE users (
    id          bigserial PRIMARY KEY,
    sub         text NOT NULL UNIQUE,              -- Zitadel subject
    email       text NOT NULL,
    name        text,
    created_at  timestamptz NOT NULL DEFAULT now(),
    last_seen   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE sessions (
    token_hash  bytea PRIMARY KEY,                 -- sha256 of the cookie value
    user_id     bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    id_token    text,                              -- for the logout at Zitadel (id_token_hint)
    created_at  timestamptz NOT NULL DEFAULT now(),
    expires_at  timestamptz NOT NULL
);
CREATE INDEX sessions_user ON sessions(user_id);
CREATE INDEX sessions_expiry ON sessions(expires_at);

CREATE TABLE quizzes (
    id           bigserial PRIMARY KEY,
    user_id      bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    subject      text NOT NULL,
    mode         text NOT NULL CHECK (mode IN ('exam', 'train', 'review')),
    title        text NOT NULL,
    blocks       jsonb NOT NULL,                    -- exam: [{key, label, minutes, count}], else one block
    scoring      jsonb NOT NULL,                    -- {right, wrong, blank}
    created_at   timestamptz NOT NULL DEFAULT now(),
    block_index  int NOT NULL DEFAULT 0,            -- exam: the block in progress (no way back)
    block_started_at timestamptz NOT NULL DEFAULT now(),
    finished_at  timestamptz,
    score        numeric(6, 2)
);
CREATE INDEX quizzes_user ON quizzes(user_id, created_at DESC);

CREATE TABLE quiz_items (
    quiz_id      bigint NOT NULL REFERENCES quizzes(id) ON DELETE CASCADE,
    position     int NOT NULL,
    block        int NOT NULL,
    item_id      text NOT NULL,
    section      text NOT NULL,
    topic        text NOT NULL,
    difficulty   int NOT NULL,
    choice       int,                               -- NULL = not answered
    correct      boolean,                           -- NULL = not answered
    answered_at  timestamptz,
    PRIMARY KEY (quiz_id, position)
);
CREATE INDEX quiz_items_item ON quiz_items(item_id);

CREATE TABLE reports (
    id           bigserial PRIMARY KEY,
    user_id      bigint REFERENCES users(id) ON DELETE SET NULL,
    item_id      text NOT NULL,
    message      text NOT NULL,
    created_at   timestamptz NOT NULL DEFAULT now(),
    resolved_at  timestamptz
);

-- sign-in in progress: kept on the server (not in a cookie), so it survives the switch between Safari and an app
-- added to the home screen on iPhone; single use, 10 minutes
CREATE TABLE login_states (
    state       text PRIMARY KEY,
    nonce       text NOT NULL,
    verifier    text NOT NULL,
    next_path   text NOT NULL DEFAULT '/',
    created_at  timestamptz NOT NULL DEFAULT now()
);
