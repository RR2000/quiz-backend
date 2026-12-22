# quiz-backend

The API of **quiz.raoulrondinella.dev**: practice questions for exams, "driving school" style. The app (mobile-first,
Italian) is in [RR2000/quiz-app](https://github.com/RR2000/quiz-app); the stack `quiz` is in the private repo
`ferraglia`.

Two ways to practise, for each subject:

- **Training** (one question at a time, by section or topic, or "allenamento mirato" on the weakest topics): the right
  answer and the explanation come right after each answer; the level of each topic adapts (easy until the last answers
  are mostly right).
- **Exam simulation**: the structure of the real exam, timed by the server, results only at the end, then every
  question with its explanation. The mistakes (from exams and training) go to **"Ripasso degli errori"** until they are
  answered right.

Progress per topic, the last exam scores, **saved questions** ("salva", then a quiz of the saved ones) and a
**"segnala errore"** button on every question (Raoul sees the reports).

Several people can use it: everything (answers, mistakes, progress, exam results, saved questions) is stored on the
server per account, keyed on the Zitadel subject, so it follows the account across devices; every read and write is
scoped to the signed-in person (tests: `test_two_people_never_see_each_other`).

## Subjects

| subject | sections | exam simulation |
|---|---|---|
| `tolc-psi` | comprensione del testo, matematica di base, ragionamento verbale, ragionamento numerico, biologia (topics of the CISIA syllabus) | 5 sections x 10 questions, 20/20/25/20/15 minutes, +1 / -0.25 / 0, no way back to a closed section |
| `informatica` | number systems, bit operations, ASCII, RGB images, programming on squared paper, propositional logic | practice format: 20 questions in 40 minutes, +1 / 0 / 0 |

No CISIA question is used: the TOLC questions are original, written or generated on the syllabus topics. The free
official CISIA exercises are linked from the app.

## Where the questions come from

- **Generators** (`quiz/content/gen_*.py`): conversions, bit operations, ASCII, RGB, robot programs, truth tables,
  equivalences, translations into logic, quantifiers and syllogisms, necessary and sufficient conditions, ordering
  puzzles, algebra, exponentials and logarithms, geometry, sets, functions, sequences, percentages, probability,
  word problems. Answers are computed; quantifier and puzzle answers are checked by brute force over every Venn model
  or every order, so a question never has two right answers. Distractors are the classic mistakes. An item id
  (`g:<generator>:<version>:<difficulty>:<seed>`) rebuilds the same question, so nothing but ids is stored.
  Thousands of variants per generator. The difficulty (1-3) changes the question, not just the label: bigger numbers,
  more steps or a harder form at level 3 (the levels of each math generator are listed at the top of `gen_math.py`).
  No two choices may have the same value written differently (`2^25` and `32^5`, `1/2` and `0,5`): such a seed is
  skipped. `tests/test_question_quality.py` scans thousands of generated questions per generator for this.
- **Written bank** (`quiz/content/bank/*.json`): biology and reading comprehension (original passages). Every item has
  one right answer, an explanation, a topic and a difficulty; the choices are shuffled per item. A question can be
  retired with `"retired": true` (its id stays reserved).

Changing a generator in a way that changes its output: bump its version in the `GENERATORS` table (old ids then stop
rendering and drop out of the review list).

## API

All under `/api`, JSON, session cookie (or a Zitadel token, below). POSTs must be JSON from the site's own origin.

| | |
|---|---|
| `GET /api/health` | 200 with the database, 503 without |
| `GET /api/me`, `GET /api/catalog` | who is signed in; subjects, sections, topics, exam structure |
| `POST /api/quizzes` | `{subject, mode: train\|exam\|review\|saved, section?, topic?, count?}` |
| `GET /api/quizzes[?subject=]`, `GET /api/quizzes/<id>` | history; one quiz (answers revealed after answering in training, at the end in exams) |
| `POST /api/quizzes/<id>/answer` | `{position, choice}`; training answers once and gets the solution; exam answers can change or be cleared (`null`) until the section closes |
| `POST /api/quizzes/<id>/next-block`, `/finish` | close the exam section (the last one ends the exam); end a quiz |
| `GET /api/stats/<subject>` | per section and topic: answered, right, recent accuracy, level; review count; last exams |
| `GET /api/bookmarks[?subject=]`, `POST /api/bookmarks` | saved questions; `{item_id, saved: true\|false}` |
| `POST /api/reports` | `{item_id, message}` ("segnala errore") |
| `GET /api/admin/reports`, `POST /api/admin/reports/<id>/resolve`, `GET /api/admin/item?id=` | admins only |

**Without a browser** (scripts, the Claude sessions, the assistant of ai.): `Authorization: Bearer <Zitadel token>`
instead of the cookie, the rules of ferraglia's `docs/api-access.md`, the same as the other apps (`quiz/api_token.py`):

- introspection with the API application of the app (`QUIZ_API_CLIENT_*`), cached 60 s by the SHA-256 of the token;
  required: active, the issuer, the `api` project in `aud`, a role `api.read` or `api.write` (else 403 `API_NO_ROLE`);
- the person: `acts_for` of the token (the machine user `raoul-claude` acts for Raoul), else its subject; the quiz
  account with that Zitadel subject, which exists after a first sign-in on the site (else 403 `API_NO_ACCOUNT`);
- `api.read`: GET and HEAD only (403 `API_READ_ONLY`); `api.write`: everything above, admin routes included for an
  admin; `/auth/*` stays for the browser (403 `API_SESSION_ONLY`);
- a bad, expired or revoked token, or Zitadel unreachable: the usual 401. Never the token in the logs.

Sign-in: `GET /auth/login?next=/...` → Zitadel (authorization code + PKCE, `ui_locales=it`) → `GET /auth/callback`.
The login state is kept in the database, not in a cookie, so it survives the iPhone switching between Safari and the app
added to the home screen. `POST /auth/logout` returns the Zitadel end-session URL.

## Configuration

| variable | |
|---|---|
| `QUIZ_BASE_URL` | public address, e.g. `https://quiz-dev.raoulrondinella.dev` |
| `QUIZ_OIDC_ISSUER`, `QUIZ_OIDC_CLIENT_ID`, `QUIZ_OIDC_CLIENT_SECRET` | Zitadel; empty secret = public client with PKCE |
| `QUIZ_OIDC_ROLE` | role of the quiz project in Zitadel (e.g. `quiz`): whoever has it may use the site, from any organization. Zitadel also refuses the others itself ("check authorization on authentication") |
| `QUIZ_OIDC_ORG_ID` | optional: the family organization; its members may use the site even without the role. No organization is forced at login, so people from other organizations (Raoul, with his passkey) can sign in too |
| `QUIZ_OIDC_IDP_ID` | optional: the "Entra con Google" button (`/auth/login?with=google`) goes straight to this identity provider; plain `/auth/login` shows the Zitadel login page |
| `QUIZ_API_CLIENT_ID`, `QUIZ_API_CLIENT_SECRET`, `QUIZ_API_PROJECT_ID` | optional: API access with Zitadel tokens, the API application of the app (ferraglia's deploy passes them from the file of its auth config); empty = off |
| `QUIZ_ALLOWED_EMAILS` | optional extra invite list: verified e-mails allowed from other organizations (secret of the deployment, never in git) |
| `QUIZ_ADMIN_EMAILS` | also allowed, and see the error reports (default `raoul@raoulrondinella.dev`) |
| `QUIZ_FOCUS_TOPICS` | `section.topic` trained first until there are 40 answers of one's own, e.g. `rv.quantificatori` |
| `QUIZ_SESSION_DAYS` | rolling session, default 90: each visit extends it |
| `QUIZ_ENV_LABEL` | e.g. `develop`, shown by the app |
| `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` | Postgres (database `quiz`) |

Session cookie: `quiz_session`, HttpOnly, Secure, SameSite=Lax, set by the server (Safari caps only script-written
cookies at 7 days). Removing an address from the invite list ends its sessions at the next request.

## Development

```
pip install -r requirements-dev.txt
QUIZ_TEST_DB_PORT=5432 python -m pytest -q     # a Postgres with database and user "quiz" (password "quiz")
ruff check .
```

Migrations: Flyway, `migrations/V<n>__*.sql`, image `quiz-backend-migrations` (ferraglia runs it before the app).
CI: lint, migrations, tests; on `main` the images `ghcr.io/rr2000/quiz-backend` and `-migrations` (`:main`,
`:sha-<7>`).

## License

MIT.
