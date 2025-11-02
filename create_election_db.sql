DROP TABLE IF EXISTS audit_log;
DROP TABLE IF EXISTS party_stats;
DROP TABLE IF EXISTS admin_user;
DROP TABLE IF EXISTS election_participation;
DROP TABLE IF EXISTS asset;
DROP TABLE IF EXISTS qualification;
DROP TABLE IF EXISTS criminal_case;
DROP TABLE IF EXISTS candidate;
DROP TABLE IF EXISTS constituency;
DROP TABLE IF EXISTS party;

CREATE DATABASE IF NOT EXISTS election_db;
USE election_db;

CREATE TABLE party (
  party_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(150) NOT NULL UNIQUE,
  abbreviation VARCHAR(20),
  founded_year YEAR,
  ideology VARCHAR(200)
);

CREATE TABLE constituency (
  const_id INT AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(150) NOT NULL,
  state VARCHAR(100) NOT NULL,
  type ENUM('Parliamentary','Assembly') NOT NULL,
  electorate_size INT,
  UNIQUE(name,state)
);

CREATE TABLE candidate (
  candidate_id INT AUTO_INCREMENT PRIMARY KEY,
  full_name VARCHAR(200) NOT NULL,
  dob DATE,
  gender ENUM('Male','Female','Other'),
  contact_info VARCHAR(255),
  addr_summary VARCHAR(500),
  photo_path VARCHAR(255),
  current_status ENUM('Active','Withdrawn','Disqualified') DEFAULT 'Active',
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE criminal_case (
  case_id INT AUTO_INCREMENT PRIMARY KEY,
  candidate_id INT NOT NULL,
  case_number VARCHAR(100),
  case_type VARCHAR(150),
  filing_date DATE,
  case_status ENUM('Pending','Closed','Disposed') DEFAULT 'Pending',
  severity ENUM('Minor','Moderate','Severe'),
  court VARCHAR(200),
  description TEXT,
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id) ON DELETE RESTRICT
);

CREATE TABLE qualification (
  qual_id INT AUTO_INCREMENT PRIMARY KEY,
  candidate_id INT NOT NULL,
  degree VARCHAR(200),
  institution VARCHAR(255),
  pass_year YEAR,
  remarks VARCHAR(400),
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id) ON DELETE CASCADE
);

CREATE TABLE asset (
  asset_id INT AUTO_INCREMENT PRIMARY KEY,
  candidate_id INT NOT NULL,
  asset_type VARCHAR(100),
  description VARCHAR(400),
  estimated_value DECIMAL(18,2),
  currency VARCHAR(10) DEFAULT 'INR',
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id) ON DELETE CASCADE
);

CREATE TABLE election_participation (
  part_id INT AUTO_INCREMENT PRIMARY KEY,
  candidate_id INT NOT NULL,
  const_id INT NOT NULL,
  party_id INT,
  election_year YEAR NOT NULL,
  votes_received INT,
  position ENUM('Winner','Runner-up','Other'),
  affidavit_url VARCHAR(255),
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id) ON DELETE CASCADE,
  FOREIGN KEY (const_id) REFERENCES constituency(const_id) ON DELETE RESTRICT,
  FOREIGN KEY (party_id) REFERENCES party(party_id) ON DELETE SET NULL
);

CREATE TABLE admin_user (
  admin_id INT AUTO_INCREMENT PRIMARY KEY,
  username VARCHAR(100) NOT NULL UNIQUE,
  password_hash VARCHAR(255) NOT NULL,
  full_name VARCHAR(200),
  role ENUM('superadmin','admin') DEFAULT 'admin',
  last_login TIMESTAMP NULL
);

CREATE TABLE party_stats (
  party_id INT PRIMARY KEY,
  candidate_count INT DEFAULT 0,
  last_updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  FOREIGN KEY (party_id) REFERENCES party(party_id) ON DELETE CASCADE
);

CREATE TABLE audit_log (
  log_id INT AUTO_INCREMENT PRIMARY KEY,
  admin_id INT,
  action VARCHAR(100) NOT NULL,
  entity VARCHAR(100) NOT NULL,
  entity_id INT,
  details TEXT,
  created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
  FOREIGN KEY (admin_id) REFERENCES admin_user(admin_id) ON DELETE SET NULL
);

CREATE INDEX idx_candidate_name ON candidate(full_name);
CREATE INDEX idx_criminal_candidate ON criminal_case(candidate_id);
CREATE INDEX idx_elec_party ON election_participation(party_id);
CREATE INDEX idx_const_state ON constituency(state);
