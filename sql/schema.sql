-- SportStat / PostgreSQL 16 -- generated from SQLAlchemy metadata
-- For documentation only. Apply migrations with Alembic, not this script.

CREATE TABLE sport_types (
	id SERIAL NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	measurement_unit VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);

CREATE TABLE users (
	id UUID NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	password_hash VARCHAR(255) NOT NULL, 
	role VARCHAR(20) NOT NULL, 
	display_name VARCHAR(150) NOT NULL, 
	token_version INTEGER DEFAULT '0' NOT NULL, 
	coach_discoverable BOOLEAN DEFAULT 'false' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT ck_user_role CHECK (role IN ('athlete','coach','admin'))
);
CREATE UNIQUE INDEX ix_users_email ON users (email);

CREATE TABLE athletes (
	id UUID NOT NULL, 
	user_id UUID NOT NULL, 
	full_name VARCHAR(150) NOT NULL, 
	birth_date DATE, 
	sport_type_id INTEGER, 
	about TEXT NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (user_id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(sport_type_id) REFERENCES sport_types (id)
);

CREATE TABLE audit_events (
	id SERIAL NOT NULL, 
	user_id UUID, 
	event_type VARCHAR(60) NOT NULL, 
	resource_type VARCHAR(60) NOT NULL, 
	resource_id VARCHAR(80) NOT NULL, 
	ip_address VARCHAR(45) DEFAULT '' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);
CREATE INDEX ix_audit_events_user_id ON audit_events (user_id);
CREATE INDEX ix_audit_events_event_type ON audit_events (event_type);

CREATE TABLE coach_links (
	id UUID NOT NULL, 
	athlete_user_id UUID NOT NULL, 
	coach_user_id UUID NOT NULL, 
	status VARCHAR(16) DEFAULT 'pending' NOT NULL, 
	share_trainings BOOLEAN DEFAULT 'false' NOT NULL, 
	share_competitions BOOLEAN DEFAULT 'false' NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	responded_at TIMESTAMP WITH TIME ZONE, 
	updated_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_coach_links_pair UNIQUE (athlete_user_id, coach_user_id), 
	CONSTRAINT ck_coach_link_status CHECK (status IN ('pending','accepted','declined','revoked')), 
	FOREIGN KEY(athlete_user_id) REFERENCES users (id) ON DELETE CASCADE, 
	FOREIGN KEY(coach_user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_coach_links_athlete_user_id ON coach_links (athlete_user_id);
CREATE INDEX ix_coach_links_coach_user_id ON coach_links (coach_user_id);

CREATE TABLE exercise_catalog (
	id SERIAL NOT NULL, 
	name VARCHAR(120) NOT NULL, 
	sport_type_id INTEGER, 
	muscle_group VARCHAR(80) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_exercise_sport UNIQUE (name, sport_type_id), 
	FOREIGN KEY(sport_type_id) REFERENCES sport_types (id)
);

CREATE TABLE user_consents (
	id SERIAL NOT NULL, 
	user_id UUID NOT NULL, 
	consent_type VARCHAR(32) NOT NULL, 
	document_version VARCHAR(32) NOT NULL, 
	document_hash VARCHAR(64) NOT NULL, 
	ip_address VARCHAR(45) DEFAULT '' NOT NULL, 
	accepted_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);
CREATE INDEX ix_user_consents_consent_type ON user_consents (consent_type);
CREATE INDEX ix_user_consents_user_id ON user_consents (user_id);

CREATE TABLE activity_records (
	id UUID NOT NULL, 
	athlete_id UUID NOT NULL, 
	sport_type_id INTEGER NOT NULL, 
	activity_type VARCHAR(20) NOT NULL, 
	occurred_at DATE NOT NULL, 
	title VARCHAR(180) NOT NULL, 
	note TEXT NOT NULL, 
	location VARCHAR(150) NOT NULL, 
	duration_min FLOAT, 
	created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(athlete_id) REFERENCES athletes (id) ON DELETE CASCADE, 
	FOREIGN KEY(sport_type_id) REFERENCES sport_types (id)
);
CREATE INDEX ix_activity_records_athlete_id ON activity_records (athlete_id);
CREATE INDEX ix_activity_records_occurred_at ON activity_records (occurred_at);
CREATE INDEX ix_activity_records_activity_type ON activity_records (activity_type);

CREATE TABLE athlete_measurements (
	id SERIAL NOT NULL, 
	athlete_id UUID NOT NULL, 
	measured_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	metric_type VARCHAR(50) NOT NULL, 
	value FLOAT NOT NULL, 
	unit VARCHAR(24) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(athlete_id) REFERENCES athletes (id) ON DELETE CASCADE
);

CREATE TABLE coach_permission_events (
	id SERIAL NOT NULL, 
	link_id UUID NOT NULL, 
	action VARCHAR(24) NOT NULL, 
	share_trainings BOOLEAN NOT NULL, 
	share_competitions BOOLEAN NOT NULL, 
	ip_address VARCHAR(45) NOT NULL, 
	occurred_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(link_id) REFERENCES coach_links (id) ON DELETE CASCADE
);
CREATE INDEX ix_coach_permission_events_link_id ON coach_permission_events (link_id);

CREATE TABLE coach_recommendations (
	id UUID NOT NULL, 
	link_id UUID NOT NULL, 
	title VARCHAR(120) NOT NULL, 
	body TEXT NOT NULL, 
	created_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(link_id) REFERENCES coach_links (id) ON DELETE CASCADE
);
CREATE INDEX ix_coach_recommendations_link_id ON coach_recommendations (link_id);

CREATE TABLE competition_results (
	id SERIAL NOT NULL, 
	activity_id UUID NOT NULL, 
	discipline VARCHAR(100) NOT NULL, 
	result_value FLOAT NOT NULL, 
	unit VARCHAR(24) NOT NULL, 
	place INTEGER, 
	rank_name VARCHAR(80) NOT NULL, 
	PRIMARY KEY (id), 
	UNIQUE (activity_id), 
	FOREIGN KEY(activity_id) REFERENCES activity_records (id) ON DELETE CASCADE
);

CREATE TABLE imports (
	id SERIAL NOT NULL, 
	athlete_id UUID NOT NULL, 
	activity_id UUID NOT NULL, 
	source_type VARCHAR(50) NOT NULL, 
	external_id VARCHAR(180) NOT NULL, 
	imported_at TIMESTAMP WITH TIME ZONE NOT NULL, 
	status VARCHAR(30) NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_activity_source_external UNIQUE (activity_id, source_type, external_id), 
	FOREIGN KEY(athlete_id) REFERENCES athletes (id) ON DELETE CASCADE, 
	FOREIGN KEY(activity_id) REFERENCES activity_records (id) ON DELETE CASCADE
);

CREATE TABLE training_exercises (
	id SERIAL NOT NULL, 
	activity_id UUID NOT NULL, 
	exercise_name VARCHAR(120) NOT NULL, 
	order_no INTEGER NOT NULL, 
	note TEXT NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(activity_id) REFERENCES activity_records (id) ON DELETE CASCADE
);

CREATE TABLE training_metrics (
	id SERIAL NOT NULL, 
	activity_id UUID NOT NULL, 
	metric_type VARCHAR(50) NOT NULL, 
	value FLOAT NOT NULL, 
	unit VARCHAR(24) NOT NULL, 
	source VARCHAR(50) NOT NULL, 
	PRIMARY KEY (id), 
	FOREIGN KEY(activity_id) REFERENCES activity_records (id) ON DELETE CASCADE
);

CREATE TABLE exercise_sets (
	id SERIAL NOT NULL, 
	exercise_id INTEGER NOT NULL, 
	set_no INTEGER NOT NULL, 
	repetitions INTEGER, 
	weight_kg FLOAT, 
	duration_sec INTEGER, 
	distance_m FLOAT, 
	PRIMARY KEY (id), 
	FOREIGN KEY(exercise_id) REFERENCES training_exercises (id) ON DELETE CASCADE
);
