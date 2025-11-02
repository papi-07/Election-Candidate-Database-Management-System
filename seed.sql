-- create database
DROP DATABASE IF EXISTS election_db;
CREATE DATABASE election_db;
USE election_db;

-- Users table (for login)
CREATE TABLE users (
  user_id INT PRIMARY KEY AUTO_INCREMENT,
  username VARCHAR(50) UNIQUE NOT NULL,
  password_hash VARCHAR(255) NOT NULL,
  role ENUM('admin','public') NOT NULL
);

-- Parties
CREATE TABLE party (
  party_id INT PRIMARY KEY AUTO_INCREMENT,
  party_name VARCHAR(100) NOT NULL,
  party_symbol VARCHAR(100)
);

-- Constituencies
CREATE TABLE constituency (
  constituency_id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(150) NOT NULL,
  district VARCHAR(100),
  voters_registered INT
);

-- Candidates
CREATE TABLE candidate (
  candidate_id INT PRIMARY KEY AUTO_INCREMENT,
  name VARCHAR(150) NOT NULL,
  age INT,
  gender VARCHAR(10),
  education VARCHAR(200),
  party_id INT,                -- NULL for independent
  constituency_id INT,
  manifesto TEXT,
  photo_url VARCHAR(255),
  contact VARCHAR(50),
  FOREIGN KEY (party_id) REFERENCES party(party_id),
  FOREIGN KEY (constituency_id) REFERENCES constituency(constituency_id)
);

-- Assets
CREATE TABLE assets (
  asset_id INT PRIMARY KEY AUTO_INCREMENT,
  candidate_id INT,
  total_assets BIGINT DEFAULT 0,
  total_liabilities BIGINT DEFAULT 0,
  declared_year INT,
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id)
);

-- Criminal cases
CREATE TABLE criminal_case (
  case_id INT PRIMARY KEY AUTO_INCREMENT,
  candidate_id INT,
  case_title VARCHAR(255),
  case_type VARCHAR(150),
  ipc_sections VARCHAR(100),
  severity ENUM('Minor','Moderate','Severe') DEFAULT 'Minor',
  status ENUM('Pending','Convicted','Acquitted') DEFAULT 'Pending',
  filing_year INT,
  source_url VARCHAR(255),
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id)
);

-- Election results
CREATE TABLE election_result (
  result_id INT PRIMARY KEY AUTO_INCREMENT,
  candidate_id INT,
  year INT,
  votes_received BIGINT,
  result ENUM('Win','Lose'),
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id)
);

-- Optional: donations table
CREATE TABLE donation (
  donation_id INT PRIMARY KEY AUTO_INCREMENT,
  candidate_id INT,
  donor_name VARCHAR(150),
  amount BIGINT,
  donation_date DATE,
  source_url VARCHAR(255),
  FOREIGN KEY (candidate_id) REFERENCES candidate(candidate_id)
);

-- Sample parties
INSERT INTO party (party_name, party_symbol) VALUES ('Party A', 'Lotus'), ('Party B','Hand'), ('Independent','Indep');

-- Sample constituencies (small sample; you will replace with full Delhi GeoJSON & DB data)
INSERT INTO constituency (name, district, voters_registered) VALUES
('North Delhi', 'North', 342000),
('South Delhi', 'South', 290000),
('East Delhi', 'East', 310000);

-- Sample candidates
INSERT INTO candidate (name, age, gender, education, party_id, constituency_id) VALUES
('Ravi Kumar', 48, 'Male', 'Graduate', 1, 1),
('Anita Verma', 52, 'Female', 'Postgraduate', 2, 1),
('Sanjay Roy', 40, 'Male', '12th', 3, 2);

-- Sample assets
INSERT INTO assets (candidate_id, total_assets, total_liabilities, declared_year) VALUES
(1, 12000000, 2000000, 2024),
(2, 5000000, 100000, 2024),
(3, 200000, 50000, 2024);

-- Sample criminal cases
INSERT INTO criminal_case (candidate_id, case_title, case_type, ipc_sections, severity, status, filing_year, source_url) VALUES
(1, 'Alleged corruption in contract', 'Corruption', '420, 409', 'Severe', 'Pending', 2022, 'https://news.example.com/case1'),
(2, 'Protest-related charges', 'Public Order', '151', 'Moderate', 'Acquitted', 2019, 'https://news.example.com/case2');

-- Sample election results
INSERT INTO election_result (candidate_id, year, votes_received, result) VALUES
(1, 2019, 90000, 'Lose'),
(2, 2019, 140000, 'Win'),
(3, 2019, 60000, 'Lose');

-- Create an admin user (we will instruct how to set password hash from Python)
-- leave placeholder; create account after hashing password in Python
INSERT INTO users (username, password_hash, role) VALUES ('admin','scrypt:32768:8:1$DbqrbexmFLyOFitH$c4a6e99782637d7c6faca1e7adff107a4c992fa4893bb3266a2527e2b526fab704e1fc5feadaf023683e9cc0e76f4bf45af5ceddb7416e6a80d0a52854655561','admin');
INSERT INTO users (username, password_hash, role) VALUES ('guest','scrypt:32768:8:1$ngYHRFBCvLY8xYu7$7bff0f554ca6159c87ddc2601599de52ad2217ebbd86aa4953d4f1b31b2fdc0aeaffdadbbc62b87e7b010b14fea4ca2199dc23ed4c33b29569c3378b29ac8e56','public');

