-- Schema created by the Phase 2 release (commit 82d90e1)
CREATE TABLE users (
	id VARCHAR(36) NOT NULL, 
	email VARCHAR(255) NOT NULL, 
	hashed_password VARCHAR(255) NOT NULL, 
	full_name VARCHAR(255) NOT NULL, 
	role VARCHAR(50), 
	department VARCHAR(100), 
	is_active BOOLEAN, 
	created_at DATETIME, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_users_email ON users (email);
CREATE TABLE models_config (
	id VARCHAR(36) NOT NULL, 
	model_name VARCHAR(100) NOT NULL, 
	type VARCHAR(50) NOT NULL, 
	provider VARCHAR(100), 
	context_length INTEGER, 
	status VARCHAR(50), 
	is_default BOOLEAN, 
	created_at DATETIME, 
	PRIMARY KEY (id)
);
CREATE TABLE machines (
	id VARCHAR(36) NOT NULL, 
	machine_code VARCHAR(50) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	category VARCHAR(100) NOT NULL, 
	department VARCHAR(100), 
	location VARCHAR(255), 
	status VARCHAR(50), 
	health_score INTEGER, 
	failure_risk VARCHAR(50), 
	temperature FLOAT, 
	vibration FLOAT, 
	pressure FLOAT, 
	rpm INTEGER, 
	installed_at DATETIME, 
	PRIMARY KEY (id)
);
CREATE UNIQUE INDEX ix_machines_machine_code ON machines (machine_code);
CREATE TABLE security_events (
	id VARCHAR(36) NOT NULL, 
	event_type VARCHAR(100) NOT NULL, 
	threat_level VARCHAR(50), 
	source_ip VARCHAR(50), 
	description TEXT NOT NULL, 
	timestamp DATETIME, 
	PRIMARY KEY (id)
);
CREATE TABLE memory_items (
	id VARCHAR(36) NOT NULL, 
	conversation_id VARCHAR(36), 
	machine_code VARCHAR(50), 
	memory_type VARCHAR(50), 
	content TEXT NOT NULL, 
	created_at DATETIME, 
	PRIMARY KEY (id)
);
CREATE TABLE agents (
	id VARCHAR(36) NOT NULL, 
	name VARCHAR(100) NOT NULL, 
	description TEXT, 
	type VARCHAR(50), 
	capabilities JSON, 
	enabled BOOLEAN, 
	configuration JSON, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	UNIQUE (name)
);
CREATE TABLE documents (
	id VARCHAR(36) NOT NULL, 
	filename VARCHAR(255) NOT NULL, 
	filepath VARCHAR(500) NOT NULL, 
	mime_type VARCHAR(100) NOT NULL, 
	size_bytes INTEGER NOT NULL, 
	department VARCHAR(100), 
	security_classification VARCHAR(50), 
	owner_id VARCHAR(36), 
	status VARCHAR(50), 
	chunk_count INTEGER, 
	uploaded_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(owner_id) REFERENCES users (id)
);
CREATE TABLE conversations (
	id VARCHAR(36) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	user_id VARCHAR(36) NOT NULL, 
	created_at DATETIME, 
	updated_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE TABLE maintenance_records (
	id VARCHAR(36) NOT NULL, 
	machine_id VARCHAR(36) NOT NULL, 
	date VARCHAR(50) NOT NULL, 
	technician VARCHAR(255) NOT NULL, 
	issue TEXT NOT NULL, 
	action_taken TEXT NOT NULL, 
	status VARCHAR(50), 
	PRIMARY KEY (id), 
	FOREIGN KEY(machine_id) REFERENCES machines (id)
);
CREATE TABLE inspection_records (
	id VARCHAR(36) NOT NULL, 
	machine_id VARCHAR(36) NOT NULL, 
	image_path VARCHAR(500) NOT NULL, 
	observation TEXT NOT NULL, 
	defect_severity VARCHAR(50), 
	confidence FLOAT, 
	recommended_action TEXT NOT NULL, 
	timestamp DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(machine_id) REFERENCES machines (id)
);
CREATE TABLE investigations (
	id VARCHAR(36) NOT NULL, 
	machine_id VARCHAR(36) NOT NULL, 
	title VARCHAR(255) NOT NULL, 
	status VARCHAR(50), 
	probable_root_cause TEXT NOT NULL, 
	confidence FLOAT, 
	hypotheses_json JSON, 
	evidence_json JSON, 
	timeline_json JSON, 
	recommendation TEXT NOT NULL, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(machine_id) REFERENCES machines (id)
);
CREATE TABLE alerts (
	id VARCHAR(36) NOT NULL, 
	machine_id VARCHAR(36) NOT NULL, 
	severity VARCHAR(50), 
	title VARCHAR(255) NOT NULL, 
	description TEXT NOT NULL, 
	is_resolved BOOLEAN, 
	timestamp DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(machine_id) REFERENCES machines (id)
);
CREATE TABLE sensor_datasets (
	id VARCHAR(36) NOT NULL, 
	machine_id VARCHAR(36), 
	file_path VARCHAR(500) NOT NULL, 
	record_count INTEGER, 
	metrics_summary_json JSON, 
	uploaded_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(machine_id) REFERENCES machines (id)
);
CREATE TABLE workflows (
	id VARCHAR(36) NOT NULL, 
	name VARCHAR(255) NOT NULL, 
	description TEXT, 
	created_by VARCHAR(36), 
	status VARCHAR(50), 
	configuration JSON, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(created_by) REFERENCES users (id)
);
CREATE TABLE audit_logs (
	id VARCHAR(36) NOT NULL, 
	timestamp DATETIME, 
	user_id VARCHAR(36), 
	action VARCHAR(100) NOT NULL, 
	resource VARCHAR(255) NOT NULL, 
	resource_type VARCHAR(100), 
	resource_id VARCHAR(255), 
	details TEXT, 
	ip_address VARCHAR(50), 
	status VARCHAR(50), 
	metadata_json JSON, 
	PRIMARY KEY (id), 
	FOREIGN KEY(user_id) REFERENCES users (id)
);
CREATE INDEX ix_audit_logs_timestamp ON audit_logs (timestamp);
CREATE TABLE document_chunks (
	id VARCHAR(36) NOT NULL, 
	document_id VARCHAR(36) NOT NULL, 
	chunk_index INTEGER NOT NULL, 
	page_number INTEGER, 
	section_title VARCHAR(255), 
	content TEXT NOT NULL, 
	metadata_json JSON, 
	embedding_json JSON, 
	PRIMARY KEY (id), 
	FOREIGN KEY(document_id) REFERENCES documents (id)
);
CREATE TABLE messages (
	id VARCHAR(36) NOT NULL, 
	conversation_id VARCHAR(36) NOT NULL, 
	sender VARCHAR(50) NOT NULL, 
	agent_name VARCHAR(100), 
	content TEXT NOT NULL, 
	metadata_json JSON, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id)
);
CREATE TABLE agent_runs (
	id VARCHAR(36) NOT NULL, 
	conversation_id VARCHAR(36) NOT NULL, 
	agent_name VARCHAR(100) NOT NULL, 
	status VARCHAR(50), 
	input_summary TEXT, 
	output_summary TEXT, 
	execution_time_ms INTEGER, 
	created_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(conversation_id) REFERENCES conversations (id)
);
CREATE TABLE tool_calls (
	id VARCHAR(36) NOT NULL, 
	agent_run_id VARCHAR(36) NOT NULL, 
	tool_name VARCHAR(100) NOT NULL, 
	parameters_json JSON, 
	result_json JSON, 
	status VARCHAR(50), 
	executed_at DATETIME, 
	PRIMARY KEY (id), 
	FOREIGN KEY(agent_run_id) REFERENCES agent_runs (id)
);
