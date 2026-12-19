-- questions saved by a person to look at again ("salva"), per account
CREATE TABLE bookmarks (
    user_id     bigint NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    item_id     text NOT NULL,
    subject     text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, item_id)
);

-- quizzes made of the saved questions
ALTER TABLE quizzes DROP CONSTRAINT quizzes_mode_check;
ALTER TABLE quizzes ADD CONSTRAINT quizzes_mode_check CHECK (mode IN ('exam', 'train', 'review', 'saved'));

-- member of the Zitadel organization of the quiz users at the last sign-in: such accounts are allowed without being
-- on the e-mail invite list (Raoul enables a person by creating her account in that organization)
ALTER TABLE users ADD COLUMN member boolean NOT NULL DEFAULT false;
