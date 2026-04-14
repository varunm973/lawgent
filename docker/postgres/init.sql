-- ================================================
-- LawGent Database Initialization
-- ================================================
-- PostgreSQL 16 setup script
-- Enables required extensions and creates schema
-- ================================================

-- Enable extensions
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "pgcrypto";
CREATE EXTENSION IF NOT EXISTS "pg_trgm";      -- Fuzzy text search
CREATE EXTENSION IF NOT EXISTS "unaccent";      -- Remove accents for search
CREATE EXTENSION IF NOT EXISTS "btree_gin";     -- GIN indexes for JSONB

-- Create schemas
CREATE SCHEMA IF NOT EXISTS audit;
CREATE SCHEMA IF NOT EXISTS corpus;

-- Set default timezone to IST
SET timezone = 'Asia/Kolkata';

-- Create enum types
DO $$
BEGIN
    -- User roles
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'user_role') THEN
        CREATE TYPE user_role AS ENUM (
            'super_admin', 'org_admin', 'managing_partner', 'senior_partner',
            'partner', 'senior_associate', 'associate', 'paralegal', 'intern'
        );
    END IF;

    -- Document status
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'document_status') THEN
        CREATE TYPE document_status AS ENUM (
            'draft', 'under_review', 'approved', 'finalized', 'archived'
        );
    END IF;

    -- Document type
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'document_type') THEN
        CREATE TYPE document_type AS ENUM (
            'contract', 'agreement', 'pleading', 'motion', 'brief',
            'affidavit', 'notice', 'letter', 'memo', 'opinion',
            'judgment', 'order', 'petition', 'reply', 'evidence', 'other'
        );
    END IF;

    -- Case status
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'case_status') THEN
        CREATE TYPE case_status AS ENUM (
            'inquiry', 'active', 'pending', 'on_hold', 'settled',
            'won', 'lost', 'dismissed', 'withdrawn', 'archived'
        );
    END IF;

    -- Court names
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'court_name') THEN
        CREATE TYPE court_name AS ENUM (
            'supreme_court', 'delhi_hc', 'bombay_hc', 'madras_hc', 'calcutta_hc',
            'allahabad_hc', 'karnataka_hc', 'gujarat_hc', 'rajasthan_hc', 'kerala_hc',
            'punjab_haryana_hc', 'andhra_pradesh_hc', 'telangana_hc', 'orissa_hc',
            'jharkhand_hc', 'chhattisgarh_hc', 'madhya_pradesh_hc', 'uttarakhand_hc',
            'himachal_pradesh_hc', 'jammu_kashmir_hc', 'patna_hc', 'gauhati_hc',
            'meghalaya_hc', 'manipur_hc', 'tripura_hc', 'sikkim_hc',
            'nclat', 'nclt', 'ncdrc', 'cci', 'itat', 'cestat',
            'cat', 'drt', 'district_court', 'other_tribunal'
        );
    END IF;

    -- Audit actions
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'audit_action') THEN
        CREATE TYPE audit_action AS ENUM (
            'login', 'logout', 'login_failed', 'password_changed', 'mfa_enabled',
            'user_created', 'user_updated', 'user_deleted', 'role_changed',
            'document_created', 'document_viewed', 'document_updated',
            'document_deleted', 'document_downloaded', 'document_shared',
            'case_created', 'case_updated', 'case_closed',
            'ai_query', 'ai_research', 'export_data', 'settings_changed'
        );
    END IF;
END$$;

-- ================================================
-- Organizations Table
-- ================================================
CREATE TABLE IF NOT EXISTS organizations (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    email VARCHAR(255),
    phone VARCHAR(20),
    address TEXT,
    city VARCHAR(100),
    state VARCHAR(100),
    country VARCHAR(100) DEFAULT 'India',
    pincode VARCHAR(10),
    bar_council_number VARCHAR(100),
    gstin VARCHAR(20),
    
    -- Settings (JSONB for flexibility)
    settings JSONB DEFAULT '{}',
    
    -- Subscription
    subscription_tier VARCHAR(50) DEFAULT 'trial',
    subscription_expires_at TIMESTAMP WITH TIME ZONE,
    storage_quota_gb INTEGER DEFAULT 10,
    storage_used_bytes BIGINT DEFAULT 0,
    
    -- Security
    encryption_key_id VARCHAR(255),
    allowed_ip_ranges TEXT[],
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    deleted_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_organizations_slug ON organizations(slug);
CREATE INDEX idx_organizations_deleted_at ON organizations(deleted_at);

-- ================================================
-- Users Table
-- ================================================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    
    -- Basic info
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100) NOT NULL,
    last_name VARCHAR(100) NOT NULL,
    phone VARCHAR(20),
    avatar_url VARCHAR(500),
    
    -- Professional info
    designation VARCHAR(100),
    bar_council_number VARCHAR(100),
    specializations TEXT[],
    
    -- Role & permissions
    role user_role DEFAULT 'associate',
    custom_permissions JSONB DEFAULT '[]',
    department_id UUID,
    
    -- Security
    is_active BOOLEAN DEFAULT TRUE,
    is_verified BOOLEAN DEFAULT FALSE,
    mfa_enabled BOOLEAN DEFAULT FALSE,
    mfa_secret VARCHAR(255),
    failed_login_attempts INTEGER DEFAULT 0,
    locked_until TIMESTAMP WITH TIME ZONE,
    password_changed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    must_change_password BOOLEAN DEFAULT FALSE,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_login_at TIMESTAMP WITH TIME ZONE,
    deleted_at TIMESTAMP WITH TIME ZONE
);

CREATE INDEX idx_users_organization_id ON users(organization_id);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_role ON users(role);
CREATE INDEX idx_users_is_active ON users(is_active);

-- ================================================
-- Audit Log Table (append-only)
-- ================================================
CREATE TABLE IF NOT EXISTS audit.logs (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- Who
    user_id UUID,
    user_email VARCHAR(255),
    organization_id UUID,
    ip_address INET,
    user_agent TEXT,
    
    -- What
    action audit_action NOT NULL,
    resource_type VARCHAR(100),
    resource_id UUID,
    
    -- Details
    details JSONB DEFAULT '{}',
    old_values JSONB,
    new_values JSONB,
    
    -- Security chain
    previous_hash VARCHAR(64),
    hash VARCHAR(64) NOT NULL,
    
    -- When
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Append-only: no UPDATE or DELETE
CREATE INDEX idx_audit_logs_user_id ON audit.logs(user_id);
CREATE INDEX idx_audit_logs_organization_id ON audit.logs(organization_id);
CREATE INDEX idx_audit_logs_action ON audit.logs(action);
CREATE INDEX idx_audit_logs_resource ON audit.logs(resource_type, resource_id);
CREATE INDEX idx_audit_logs_created_at ON audit.logs(created_at DESC);

-- ================================================
-- Legal Corpus Tables
-- ================================================

-- Judgments
CREATE TABLE IF NOT EXISTS corpus.judgments (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    -- Citation
    citation VARCHAR(500) UNIQUE NOT NULL,
    citation_normalized VARCHAR(500),
    
    -- Basic info
    title TEXT NOT NULL,
    court court_name NOT NULL,
    bench TEXT[],
    judgment_date DATE NOT NULL,
    
    -- Content
    content TEXT NOT NULL,
    headnotes TEXT,
    ratio_decidendi TEXT,
    obiter_dicta TEXT,
    
    -- Classification
    subject_areas TEXT[],
    acts_referred TEXT[],
    sections_referred TEXT[],
    legal_concepts TEXT[],
    
    -- Metadata
    petitioner VARCHAR(500),
    respondent VARCHAR(500),
    case_type VARCHAR(100),
    appeal_from VARCHAR(500),
    
    -- AI-generated
    ai_summary TEXT,
    ai_key_points TEXT[],
    importance_score FLOAT DEFAULT 0.5,
    
    -- Embeddings stored in vector DB
    embedding_id VARCHAR(255),
    
    -- Source
    source VARCHAR(100),
    source_url TEXT,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_judgments_citation ON corpus.judgments(citation);
CREATE INDEX idx_judgments_court ON corpus.judgments(court);
CREATE INDEX idx_judgments_date ON corpus.judgments(judgment_date DESC);
CREATE INDEX idx_judgments_subject ON corpus.judgments USING GIN(subject_areas);
CREATE INDEX idx_judgments_acts ON corpus.judgments USING GIN(acts_referred);

-- Acts (Statutes)
CREATE TABLE IF NOT EXISTS corpus.acts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    
    name VARCHAR(500) NOT NULL,
    short_name VARCHAR(200),
    act_number VARCHAR(50),
    year INTEGER NOT NULL,
    
    -- Classification
    category VARCHAR(100),
    jurisdiction VARCHAR(100) DEFAULT 'Central',
    ministry VARCHAR(200),
    
    -- Content
    preamble TEXT,
    full_text TEXT,
    
    -- Status
    is_active BOOLEAN DEFAULT TRUE,
    repealed_by UUID REFERENCES corpus.acts(id),
    repealed_date DATE,
    
    -- Amendments
    amendment_history JSONB DEFAULT '[]',
    
    -- Source
    source_url TEXT,
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_acts_name ON corpus.acts(name);
CREATE INDEX idx_acts_year ON corpus.acts(year);
CREATE INDEX idx_acts_category ON corpus.acts(category);

-- Act Sections
CREATE TABLE IF NOT EXISTS corpus.act_sections (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    act_id UUID REFERENCES corpus.acts(id) ON DELETE CASCADE,
    
    section_number VARCHAR(50) NOT NULL,
    section_title VARCHAR(500),
    content TEXT NOT NULL,
    
    -- Hierarchy
    parent_section_id UUID REFERENCES corpus.act_sections(id),
    section_order INTEGER,
    
    -- Analysis
    ai_explanation TEXT,
    key_concepts TEXT[],
    related_sections UUID[],
    
    -- Embedding
    embedding_id VARCHAR(255),
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_sections_act ON corpus.act_sections(act_id);
CREATE INDEX idx_sections_number ON corpus.act_sections(section_number);

-- ================================================
-- Documents Table
-- ================================================
CREATE TABLE IF NOT EXISTS documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    organization_id UUID REFERENCES organizations(id) ON DELETE CASCADE,
    case_id UUID,
    
    -- Basic info
    name VARCHAR(255) NOT NULL,
    description TEXT,
    document_type document_type DEFAULT 'other',
    
    -- File info
    file_path TEXT NOT NULL,
    file_name VARCHAR(255) NOT NULL,
    file_size BIGINT NOT NULL,
    mime_type VARCHAR(100) NOT NULL,
    file_hash VARCHAR(64),
    
    -- Version control
    version INTEGER DEFAULT 1,
    parent_document_id UUID REFERENCES documents(id),
    is_latest BOOLEAN DEFAULT TRUE,
    
    -- Status
    status document_status DEFAULT 'draft',
    
    -- Access control
    is_confidential BOOLEAN DEFAULT FALSE,
    allowed_user_ids UUID[],
    allowed_department_ids UUID[],
    
    -- AI analysis
    ai_summary TEXT,
    extracted_text TEXT,
    extracted_entities JSONB,
    
    -- Classification
    tags TEXT[],
    categories TEXT[],
    
    -- Search
    search_vector TSVECTOR,
    
    -- Ownership
    created_by_id UUID REFERENCES users(id),
    last_modified_by_id UUID REFERENCES users(id),
    
    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    deleted_at TIMESTAMP WITH TIME ZONE,
    deleted_by_id UUID REFERENCES users(id)
);

CREATE INDEX idx_documents_organization ON documents(organization_id);
CREATE INDEX idx_documents_case ON documents(case_id);
CREATE INDEX idx_documents_type ON documents(document_type);
CREATE INDEX idx_documents_status ON documents(status);
CREATE INDEX idx_documents_search ON documents USING GIN(search_vector);
CREATE INDEX idx_documents_tags ON documents USING GIN(tags);

-- ================================================
-- Functions
-- ================================================

-- Update search vector on document change
CREATE OR REPLACE FUNCTION update_document_search_vector()
RETURNS TRIGGER AS $$
BEGIN
    NEW.search_vector := 
        setweight(to_tsvector('english', COALESCE(NEW.name, '')), 'A') ||
        setweight(to_tsvector('english', COALESCE(NEW.description, '')), 'B') ||
        setweight(to_tsvector('english', COALESCE(NEW.extracted_text, '')), 'C');
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_document_search_vector
    BEFORE INSERT OR UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION update_document_search_vector();

-- Update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trigger_organizations_updated_at
    BEFORE UPDATE ON organizations
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trigger_users_updated_at
    BEFORE UPDATE ON users
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER trigger_documents_updated_at
    BEFORE UPDATE ON documents
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ================================================
-- Initial Data
-- ================================================

-- Insert Indian Contract Act 1872 (required for first deliverable)
INSERT INTO corpus.acts (id, name, short_name, act_number, year, category, jurisdiction, preamble)
VALUES (
    '00000000-0000-0000-0000-000000000001',
    'The Indian Contract Act',
    'Contract Act',
    '9',
    1872,
    'Civil Law',
    'Central',
    'An Act to define and amend certain parts of the law relating to contracts.'
) ON CONFLICT DO NOTHING;

-- Grant permissions
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO lawgent;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA audit TO lawgent;
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA corpus TO lawgent;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO lawgent;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA audit TO lawgent;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA corpus TO lawgent;

-- Output success message
DO $$
BEGIN
    RAISE NOTICE '================================================';
    RAISE NOTICE 'LawGent Database Initialized Successfully';
    RAISE NOTICE '================================================';
END$$;
