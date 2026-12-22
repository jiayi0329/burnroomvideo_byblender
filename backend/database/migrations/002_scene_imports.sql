-- Independent scan source imports. Does not modify historical room/render rows.
CREATE TABLE scene_import_jobs (
 import_id text PRIMARY KEY,
 provider text NOT NULL CHECK(provider = '4dkankan'),
 scene_code text NOT NULL,
 scene_name text NOT NULL,
 idempotency_key_hash text NOT NULL UNIQUE CHECK(idempotency_key_hash ~ '^[a-f0-9]{64}$'),
 request_hash text NOT NULL CHECK(request_hash ~ '^[a-f0-9]{64}$'),
 state text NOT NULL DEFAULT 'queued' CHECK(state IN ('queued','running','completed','failed','interrupted')),
 phase text CHECK(phase IN ('resolving','downloading','validating','persisting')),
 revision bigint NOT NULL DEFAULT 0,
 completed_files integer NOT NULL DEFAULT 0 CHECK(completed_files >= 0),
 total_files integer CHECK(total_files >= completed_files),
 downloaded_bytes bigint NOT NULL DEFAULT 0 CHECK(downloaded_bytes >= 0),
 total_download_bytes bigint CHECK(total_download_bytes >= downloaded_bytes),
 current_file text,
 error_code text,
 trace_id text,
 worker_token text,
 lease_until timestamptz,
 created_at timestamptz NOT NULL DEFAULT now(),
 started_at timestamptz,
 updated_at timestamptz NOT NULL DEFAULT now(),
 finished_at timestamptz,
 CHECK(import_id ~ '^import-[a-f0-9]{32}$')
);
CREATE UNIQUE INDEX scene_import_one_source ON scene_import_jobs(provider,scene_code)
 WHERE state IN ('queued','running','completed');
CREATE INDEX scene_import_recent ON scene_import_jobs(created_at DESC,import_id DESC);

-- Each confirmed submission remains recoverable even when it reuses a source.
CREATE TABLE scene_import_submissions (
 key_hash text PRIMARY KEY CHECK(key_hash ~ '^[a-f0-9]{64}$'),
 request_hash text NOT NULL CHECK(request_hash ~ '^[a-f0-9]{64}$'),
 import_id text NOT NULL REFERENCES scene_import_jobs(import_id),
 created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE scan_model_versions (
 version_id text PRIMARY KEY,
 scene_id bigint NOT NULL REFERENCES scenes(id),
 import_id text NOT NULL UNIQUE REFERENCES scene_import_jobs(import_id),
 manifest_sha256 text NOT NULL CHECK(manifest_sha256 ~ '^[a-f0-9]{64}$'),
 validation_summary jsonb NOT NULL,
 spatial_status text NOT NULL DEFAULT 'unconfigured' CHECK(spatial_status = 'unconfigured'),
 created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE scene_import_files (
 import_id text NOT NULL REFERENCES scene_import_jobs(import_id),
 relative_path text NOT NULL,
 role text NOT NULL CHECK(role IN ('model','material','texture','points','manifest')),
 origin text NOT NULL CHECK(origin IN ('vendor_download','vendor_api_generated','system_generated')),
 size_bytes bigint CHECK(size_bytes >= 0),
 sha256 text CHECK(sha256 ~ '^[a-f0-9]{64}$'),
 download_status text NOT NULL DEFAULT 'pending' CHECK(download_status IN ('pending','running','completed','failed')),
 validation_status text NOT NULL DEFAULT 'pending' CHECK(validation_status IN ('pending','passed','failed')),
 storage_status text NOT NULL DEFAULT 'pending' CHECK(storage_status IN ('pending','verified','failed')),
 bucket text,
 object_key text,
 asset_id bigint REFERENCES assets(id),
 PRIMARY KEY(import_id,relative_path),
 CHECK((bucket IS NULL) = (object_key IS NULL)),
 CHECK(storage_status <> 'verified' OR (bucket IS NOT NULL AND sha256 IS NOT NULL AND size_bytes IS NOT NULL)),
 CHECK(relative_path <> '' AND relative_path !~ '(^/|(^|/)\.\.(/|$)|\\)')
);
