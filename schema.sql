-- ==========================================================================
-- Explore Duniya 2.0 - MySQL reference schema
-- The app runs on SQLite out of the box (zero setup). If you later want to
-- switch back to MySQL, run this file and swap the DB layer in db.py.
-- ==========================================================================

CREATE DATABASE IF NOT EXISTS explore_duniya
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE explore_duniya;

CREATE TABLE IF NOT EXISTS users (
  id         INT AUTO_INCREMENT PRIMARY KEY,
  name       VARCHAR(120)  NOT NULL,
  age        INT,
  email      VARCHAR(190)  NOT NULL UNIQUE,      -- the unique key for every detail
  password   VARCHAR(255)  NOT NULL,             -- pbkdf2_sha256$iterations$salt$hash
  created_at TIMESTAMP     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS packages (
  id               INT AUTO_INCREMENT PRIMARY KEY,
  name             VARCHAR(160)   NOT NULL UNIQUE,
  location         VARCHAR(200)   NOT NULL,
  country          VARCHAR(40)     NOT NULL DEFAULT 'India',
  duration         VARCHAR(60)     NOT NULL,
  price_per_person INT             NOT NULL,
  emoji            VARCHAR(16)     NOT NULL DEFAULT '🧳',
  theme            TINYINT         NOT NULL DEFAULT 0,
  best_time        VARCHAR(60),
  description      TEXT,
  created_at       TIMESTAMP       NOT NULL DEFAULT CURRENT_TIMESTAMP,
  INDEX idx_country (country)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS bookings (
  id               INT AUTO_INCREMENT PRIMARY KEY,
  code             VARCHAR(20)  NOT NULL UNIQUE,
  user_id          INT          NOT NULL,
  package_id       INT          NOT NULL,
  travel_date      DATE         NOT NULL,
  males            INT          NOT NULL DEFAULT 0,
  females          INT          NOT NULL DEFAULT 0,
  children         INT          NOT NULL DEFAULT 0,
  total_travellers INT          NOT NULL,
  total_cost       INT          NOT NULL,
  status           VARCHAR(20)  NOT NULL DEFAULT 'confirmed',
  email_status     VARCHAR(20)  NOT NULL DEFAULT 'pending',
  created_at       TIMESTAMP    NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_bk_user    FOREIGN KEY (user_id)    REFERENCES users(id)    ON DELETE CASCADE,
  CONSTRAINT fk_bk_package FOREIGN KEY (package_id) REFERENCES packages(id) ON DELETE CASCADE,
  INDEX idx_user (user_id)
) ENGINE=InnoDB;
