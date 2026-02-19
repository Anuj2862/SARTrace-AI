-- SAR Narrative Generator Database Schema

-- Users table for RBAC
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,
    hashed_password VARCHAR(255) NOT NULL,
    role VARCHAR(50) NOT NULL CHECK (role IN ('analyst', 'manager', 'auditor', 'admin')),
    full_name VARCHAR(200),
    email VARCHAR(200),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Cases table
CREATE TABLE IF NOT EXISTS cases (
    id SERIAL PRIMARY KEY,
    case_id VARCHAR(100) UNIQUE NOT NULL,
    raw_data JSONB NOT NULL,
    alerts_triggered JSONB,
    risk_score INTEGER DEFAULT 0,
    case_summary JSONB,
    evidence_map JSONB,
    status VARCHAR(50) DEFAULT 'new' CHECK (status IN ('new', 'processing', 'draft', 'under_review', 'approved', 'rejected')),
    created_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- SAR Reports table
CREATE TABLE IF NOT EXISTS sar_reports (
    id SERIAL PRIMARY KEY,
    case_id VARCHAR(100) NOT NULL REFERENCES cases(case_id),
    version INTEGER DEFAULT 1,
    draft_text TEXT,
    final_text TEXT,
    html_report TEXT,
    pdf_path VARCHAR(500),
    status VARCHAR(50) DEFAULT 'draft' CHECK (status IN ('draft', 'submitted', 'approved', 'rejected')),
    reviewer_comments TEXT,
    created_by INTEGER REFERENCES users(id),
    reviewed_by INTEGER REFERENCES users(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Audit Logs table (most critical)
CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    case_id VARCHAR(100),
    event_type VARCHAR(100) NOT NULL,
    event_payload JSONB,
    user_id INTEGER REFERENCES users(id),
    ip_address VARCHAR(50),
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- User Actions table
CREATE TABLE IF NOT EXISTS user_actions (
    id SERIAL PRIMARY KEY,
    user_id INTEGER REFERENCES users(id),
    action VARCHAR(200) NOT NULL,
    target_type VARCHAR(100),
    target_id VARCHAR(200),
    details JSONB,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_cases_case_id ON cases(case_id);
CREATE INDEX IF NOT EXISTS idx_sar_reports_case_id ON sar_reports(case_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_case_id ON audit_logs(case_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_timestamp ON audit_logs(timestamp);
CREATE INDEX IF NOT EXISTS idx_user_actions_user_id ON user_actions(user_id);

-- Seed default users (passwords are bcrypt hashed for 'password')
INSERT INTO users (username, hashed_password, role, full_name, email) VALUES
    ('analyst1', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', 'analyst', 'Priya Sharma', 'priya@sarbank.com'),
    ('manager1', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', 'manager', 'Rajesh Kumar', 'rajesh@sarbank.com'),
    ('auditor1', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', 'auditor', 'Anita Verma', 'anita@sarbank.com'),
    ('admin', '$2b$12$EixZaYVK1fsbw1ZfbX3OXePaWxn96p36WQoeG6Lruj3vjPGga31lW', 'admin', 'System Admin', 'admin@sarbank.com')
ON CONFLICT (username) DO NOTHING;
