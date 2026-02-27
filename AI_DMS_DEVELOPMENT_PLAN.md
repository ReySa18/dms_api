# AI DMS Development Plan
## Rencana Pengembangan untuk AI Coding Agent

**Project:** Document Management System dengan AI Chatbot (RAGFlow Integration)  
**Tech Stack:** FastAPI + React/Next.js + SQLite + Tailwind CSS + shadcn/ui  
**Target:** MVP Production-Ready  

---

## 📋 Table of Contents

1. [Project Overview](#project-overview)
2. [Tech Stack Details](#tech-stack-details)
3. [Database Schema](#database-schema)
4. [Project Structure](#project-structure)
5. [Development Phases](#development-phases)
6. [API Endpoints Specification](#api-endpoints-specification)
7. [RAGFlow Integration Guide](#ragflow-integration-guide)
8. [Testing Strategy](#testing-strategy)
9. [Deployment Considerations](#deployment-considerations)

---

## 🎯 Project Overview

### Goals
- Build a secure, role-based Document Management System
- Integrate with RAGFlow for AI-powered document query
- Support hierarchical organization (Division → Folder → Files)
- Implement approval workflow for document uploads
- Maintain comprehensive audit logging

### Key Features
1. **Authentication & Authorization** - JWT-based auth with RBAC
2. **File Management** - Upload, organize, and manage documents
3. **Approval Workflow** - Superadmin approval before AI indexing
4. **Division & Folder Management** - Hierarchical organization
5. **AI Chat** - RAGFlow-powered document Q&A
6. **Audit Trail** - Complete activity logging

---

## 🛠 Tech Stack Details

### Backend
```
- Framework: FastAPI (Python 3.10+)
- Database: SQLite with SQLAlchemy ORM
- Authentication: JWT (python-jose)
- File Storage: Local filesystem with path in DB
- API Documentation: Auto-generated Swagger/OpenAPI
- Validation: Pydantic v2
- Environment: python-dotenv
```

### Frontend
```
- Framework: Next.js 14+ (App Router)
- UI Library: React 18+
- Styling: Tailwind CSS 3+
- Components: shadcn/ui
- State Management: React Query (TanStack Query)
- Forms: React Hook Form + Zod
- HTTP Client: Axios
- Notifications: sonner (toast notifications)
```

### External Services
```
- AI/RAG: RAGFlow (cloud-hosted)
- File Processing: python-docx, PyPDF2, openpyxl
```

---

## 🗄 Database Schema

### Tables Overview

```sql
-- Users Table
CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username VARCHAR(50) UNIQUE NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100),
    role_id INTEGER NOT NULL,
    division_id INTEGER NOT NULL,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (role_id) REFERENCES roles(id),
    FOREIGN KEY (division_id) REFERENCES divisions(id)
);

-- Roles Table
CREATE TABLE roles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(50) UNIQUE NOT NULL,
    description TEXT,
    is_superadmin BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Permissions Table
CREATE TABLE permissions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    module VARCHAR(50) NOT NULL,  -- Division, Folder, File, AIChat, User, Role, AuditLog
    action VARCHAR(50) NOT NULL,  -- Create, Browse, Edit, Delete, Search, Approve
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Role Permissions (Many-to-Many)
CREATE TABLE role_permissions (
    role_id INTEGER NOT NULL,
    permission_id INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (role_id, permission_id),
    FOREIGN KEY (role_id) REFERENCES roles(id) ON DELETE CASCADE,
    FOREIGN KEY (permission_id) REFERENCES permissions(id) ON DELETE CASCADE
);

-- Divisions Table
CREATE TABLE divisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    created_by INTEGER,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- Folders Table (Hierarchical)
CREATE TABLE folders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    division_id INTEGER NOT NULL,
    parent_folder_id INTEGER,  -- NULL for root folders
    path VARCHAR(500),  -- Computed path for hierarchy (e.g., "/root/sub1/sub2")
    created_by INTEGER NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (division_id) REFERENCES divisions(id) ON DELETE CASCADE,
    FOREIGN KEY (parent_folder_id) REFERENCES folders(id) ON DELETE CASCADE,
    FOREIGN KEY (created_by) REFERENCES users(id)
);

-- Files Table
CREATE TABLE files (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(50) NOT NULL,  -- PDF, DOCX, XLSX
    file_path VARCHAR(500) NOT NULL,  -- Physical path on server
    file_size INTEGER,  -- in bytes
    folder_id INTEGER NOT NULL,
    division_id INTEGER NOT NULL,
    uploaded_by INTEGER NOT NULL,
    status VARCHAR(20) DEFAULT 'pending',  -- pending, approved, rejected
    approved_by INTEGER,
    approved_at TIMESTAMP,
    rejection_reason TEXT,
    ragflow_document_id VARCHAR(100),  -- ID dari RAGFlow setelah di-approve
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (folder_id) REFERENCES folders(id) ON DELETE CASCADE,
    FOREIGN KEY (division_id) REFERENCES divisions(id) ON DELETE CASCADE,
    FOREIGN KEY (uploaded_by) REFERENCES users(id),
    FOREIGN KEY (approved_by) REFERENCES users(id)
);

-- Chat Sessions Table
CREATE TABLE chat_sessions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    division_id INTEGER NOT NULL,
    title VARCHAR(200),  -- Auto-generated or user-defined
    ragflow_session_id VARCHAR(100),  -- Session ID dari RAGFlow
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (division_id) REFERENCES divisions(id)
);

-- Chat Messages Table
CREATE TABLE chat_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    session_id INTEGER NOT NULL,
    role VARCHAR(20) NOT NULL,  -- user, assistant
    content TEXT NOT NULL,
    source_documents TEXT,  -- JSON array of document references
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES chat_sessions(id) ON DELETE CASCADE
);

-- Audit Logs Table
CREATE TABLE audit_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER,
    action VARCHAR(100) NOT NULL,  -- LOGIN, CREATE_USER, UPLOAD_FILE, etc.
    entity_type VARCHAR(50),  -- User, Role, Division, Folder, File, etc.
    entity_id INTEGER,
    details TEXT,  -- JSON string with additional information
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id)
);

-- Notifications Table
CREATE TABLE notifications (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    type VARCHAR(50) NOT NULL,  -- FILE_UPLOADED, FILE_APPROVED, FILE_REJECTED, etc.
    title VARCHAR(200) NOT NULL,
    message TEXT NOT NULL,
    related_entity_type VARCHAR(50),
    related_entity_id INTEGER,
    is_read BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
);
```

### Indexes for Performance

```sql
-- User lookups
CREATE INDEX idx_users_username ON users(username);
CREATE INDEX idx_users_email ON users(email);
CREATE INDEX idx_users_division ON users(division_id);
CREATE INDEX idx_users_role ON users(role_id);

-- File searches
CREATE INDEX idx_files_division ON files(division_id);
CREATE INDEX idx_files_folder ON files(folder_id);
CREATE INDEX idx_files_status ON files(status);
CREATE INDEX idx_files_uploaded_by ON files(uploaded_by);
CREATE INDEX idx_files_created_at ON files(created_at);

-- Folder hierarchy
CREATE INDEX idx_folders_division ON folders(division_id);
CREATE INDEX idx_folders_parent ON folders(parent_folder_id);

-- Chat lookups
CREATE INDEX idx_chat_sessions_user ON chat_sessions(user_id);
CREATE INDEX idx_chat_messages_session ON chat_messages(session_id);

-- Audit logs
CREATE INDEX idx_audit_logs_user ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_action ON audit_logs(action);
CREATE INDEX idx_audit_logs_created ON audit_logs(created_at);

-- Notifications
CREATE INDEX idx_notifications_user ON notifications(user_id);
CREATE INDEX idx_notifications_read ON notifications(is_read);
```

---

## 📁 Project Structure

```
ai-dms/
│
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                    # FastAPI app initialization
│   │   ├── config.py                  # Configuration settings
│   │   ├── database.py                # Database connection & session
│   │   │
│   │   ├── models/                    # SQLAlchemy models
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── role.py
│   │   │   ├── permission.py
│   │   │   ├── division.py
│   │   │   ├── folder.py
│   │   │   ├── file.py
│   │   │   ├── chat.py
│   │   │   ├── audit_log.py
│   │   │   └── notification.py
│   │   │
│   │   ├── schemas/                   # Pydantic schemas (DTOs)
│   │   │   ├── __init__.py
│   │   │   ├── user.py
│   │   │   ├── role.py
│   │   │   ├── division.py
│   │   │   ├── folder.py
│   │   │   ├── file.py
│   │   │   ├── chat.py
│   │   │   ├── audit_log.py
│   │   │   └── auth.py
│   │   │
│   │   ├── api/                       # API routes
│   │   │   ├── __init__.py
│   │   │   ├── deps.py                # Dependencies (auth, db session)
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── auth.py
│   │   │       ├── users.py
│   │   │       ├── roles.py
│   │   │       ├── divisions.py
│   │   │       ├── folders.py
│   │   │       ├── files.py
│   │   │       ├── approvals.py
│   │   │       ├── chat.py
│   │   │       ├── audit_logs.py
│   │   │       └── notifications.py
│   │   │
│   │   ├── services/                  # Business logic
│   │   │   ├── __init__.py
│   │   │   ├── auth_service.py
│   │   │   ├── user_service.py
│   │   │   ├── role_service.py
│   │   │   ├── division_service.py
│   │   │   ├── folder_service.py
│   │   │   ├── file_service.py
│   │   │   ├── approval_service.py
│   │   │   ├── chat_service.py
│   │   │   ├── ragflow_service.py     # RAGFlow integration
│   │   │   ├── notification_service.py
│   │   │   └── audit_service.py
│   │   │
│   │   ├── core/                      # Core utilities
│   │   │   ├── __init__.py
│   │   │   ├── security.py            # Password hashing, JWT
│   │   │   ├── permissions.py         # Permission checking logic
│   │   │   └── exceptions.py          # Custom exceptions
│   │   │
│   │   └── utils/                     # Helper utilities
│   │       ├── __init__.py
│   │       ├── file_handler.py        # File upload/download
│   │       ├── document_parser.py     # PDF/DOCX/XLSX parsing
│   │       └── validators.py
│   │
│   ├── alembic/                       # Database migrations
│   │   ├── versions/
│   │   └── env.py
│   │
│   ├── tests/                         # Backend tests
│   │   ├── __init__.py
│   │   ├── conftest.py
│   │   └── test_*.py
│   │
│   ├── uploads/                       # File storage directory
│   │   └── .gitkeep
│   │
│   ├── .env.example
│   ├── .env
│   ├── requirements.txt
│   ├── alembic.ini
│   └── README.md
│
├── frontend/
│   ├── src/
│   │   ├── app/                       # Next.js App Router
│   │   │   ├── layout.tsx
│   │   │   ├── page.tsx               # Landing/Login page
│   │   │   ├── (auth)/                # Auth group
│   │   │   │   ├── login/
│   │   │   │   └── layout.tsx
│   │   │   └── (dashboard)/           # Protected routes group
│   │   │       ├── layout.tsx         # Dashboard layout with sidebar
│   │   │       ├── dashboard/
│   │   │       ├── files/
│   │   │       ├── folders/
│   │   │       ├── divisions/
│   │   │       ├── users/             # [Superadmin]
│   │   │       ├── roles/             # [Superadmin]
│   │   │       ├── approvals/         # [Superadmin]
│   │   │       ├── audit-logs/        # [Superadmin]
│   │   │       ├── chat/
│   │   │       └── profile/
│   │   │
│   │   ├── components/                # React components
│   │   │   ├── ui/                    # shadcn/ui components
│   │   │   ├── layout/
│   │   │   │   ├── Sidebar.tsx
│   │   │   │   ├── Header.tsx
│   │   │   │   └── Layout.tsx
│   │   │   ├── files/
│   │   │   │   ├── FileUpload.tsx
│   │   │   │   ├── FileList.tsx
│   │   │   │   ├── FileCard.tsx
│   │   │   │   └── FilePreview.tsx
│   │   │   ├── folders/
│   │   │   │   ├── FolderTree.tsx
│   │   │   │   └── FolderBreadcrumb.tsx
│   │   │   ├── chat/
│   │   │   │   ├── ChatWindow.tsx
│   │   │   │   ├── ChatMessage.tsx
│   │   │   │   ├── ChatInput.tsx
│   │   │   │   └── ChatHistory.tsx
│   │   │   ├── users/
│   │   │   │   ├── UserForm.tsx
│   │   │   │   └── UserTable.tsx
│   │   │   └── common/
│   │   │       ├── DataTable.tsx
│   │   │       ├── SearchBar.tsx
│   │   │       ├── ConfirmDialog.tsx
│   │   │       └── LoadingSpinner.tsx
│   │   │
│   │   ├── lib/                       # Utilities & configs
│   │   │   ├── api.ts                 # Axios instance
│   │   │   ├── auth.ts                # Auth helpers
│   │   │   ├── permissions.ts         # Permission checking
│   │   │   └── utils.ts               # Helper functions
│   │   │
│   │   ├── hooks/                     # Custom React hooks
│   │   │   ├── useAuth.ts
│   │   │   ├── usePermissions.ts
│   │   │   ├── useFileUpload.ts
│   │   │   └── useChat.ts
│   │   │
│   │   ├── types/                     # TypeScript types
│   │   │   ├── api.ts
│   │   │   ├── user.ts
│   │   │   ├── file.ts
│   │   │   └── chat.ts
│   │   │
│   │   └── styles/
│   │       └── globals.css
│   │
│   ├── public/
│   ├── .env.example
│   ├── .env.local
│   ├── next.config.js
│   ├── tailwind.config.js
│   ├── tsconfig.json
│   ├── package.json
│   └── README.md
│
├── docs/                              # Documentation
│   ├── api-documentation.md
│   ├── deployment-guide.md
│   └── user-manual.md
│
├── .gitignore
├── docker-compose.yml                 # Optional: for deployment
└── README.md
```

---

## 🚀 Development Phases

### **PHASE 1: Foundation & Authentication** (Priority 1)
**Estimated Time:** 5-7 days

#### Backend Tasks
1. **Project Setup**
   ```bash
   # AI Agent Prompt:
   "Setup FastAPI project with SQLite database. Include:
   - Project structure as specified
   - SQLAlchemy models for User, Role, Permission tables
   - Alembic for migrations
   - Environment configuration with .env
   - CORS middleware setup
   - Requirements.txt with all dependencies"
   ```

2. **Database Models & Migrations**
   ```bash
   # AI Agent Prompt:
   "Create SQLAlchemy models for:
   - User model with password hashing
   - Role model with is_superadmin flag
   - Permission model for RBAC
   - Role-Permission many-to-many relationship
   - Division model
   Generate Alembic migration scripts"
   ```

3. **Authentication System**
   ```bash
   # AI Agent Prompt:
   "Implement JWT authentication with:
   - Login endpoint (username/email + password)
   - Token generation (access + refresh tokens)
   - Password hashing with bcrypt
   - Token verification middleware
   - User session management
   - Logout functionality"
   ```

4. **Authorization Middleware**
   ```bash
   # AI Agent Prompt:
   "Create RBAC middleware that:
   - Checks user permissions based on role
   - Validates division access
   - Returns 403 for unauthorized access
   - Includes permission decorators for routes
   - Logs all authorization attempts"
   ```

5. **Seed Data Script**
   ```bash
   # AI Agent Prompt:
   "Create database seeding script with:
   - Default Superadmin role with all permissions
   - Default Staff role with limited permissions
   - Test divisions (IT, HR, Finance)
   - Admin user account
   - Sample permissions for all modules"
   ```

#### Frontend Tasks
1. **Project Setup**
   ```bash
   # AI Agent Prompt:
   "Setup Next.js 14 project with App Router:
   - TypeScript configuration
   - Tailwind CSS setup
   - Install shadcn/ui components (button, input, form, card, dialog)
   - Configure Axios for API calls
   - Setup TanStack Query (React Query)
   - Environment variables configuration"
   ```

2. **Authentication UI**
   ```bash
   # AI Agent Prompt:
   "Create login page with:
   - Responsive login form (username/email + password)
   - Form validation with Zod
   - Loading states
   - Error messages display
   - Remember me functionality
   - JWT token storage in localStorage/cookies
   - Redirect after successful login"
   ```

3. **Protected Route Setup**
   ```bash
   # AI Agent Prompt:
   "Implement route protection:
   - Auth context provider
   - useAuth hook for checking login status
   - Automatic redirect to login for protected routes
   - Token refresh mechanism
   - Logout functionality
   - 401 error handling"
   ```

4. **Dashboard Layout**
   ```bash
   # AI Agent Prompt:
   "Create dashboard layout with:
   - Responsive sidebar navigation
   - Top header with user info and logout
   - Permission-based menu items visibility
   - Mobile-responsive hamburger menu
   - Breadcrumb navigation
   - Using shadcn/ui components"
   ```

#### Integration
- Test end-to-end login flow
- Verify token-based authentication
- Test permission-based UI rendering

---

### **PHASE 2: File Management & Upload Approval** (Priority 2)
**Estimated Time:** 7-10 days

#### Backend Tasks
1. **File Models & Storage**
   ```bash
   # AI Agent Prompt:
   "Create file management system:
   - File model with all metadata fields
   - File upload endpoint with multipart support
   - Local file storage in /uploads with organized structure
   - File validation (type, size limits)
   - Support PDF, DOCX, XLSX formats
   - Generate unique filenames to prevent collisions"
   ```

2. **File CRUD Operations**
   ```bash
   # AI Agent Prompt:
   "Implement file operations:
   - Upload file with metadata
   - List files with pagination, sorting, filtering
   - Get file details
   - Download file endpoint
   - Update file metadata
   - Delete file (soft delete option)
   - Search files by name, type, date
   - Recent files endpoint"
   ```

3. **File Approval Workflow**
   ```bash
   # AI Agent Prompt:
   "Create approval system:
   - File status: pending, approved, rejected
   - Approve endpoint (superadmin only)
   - Reject endpoint with reason (superadmin only)
   - List pending files for approval
   - File preview endpoint (return file content)
   - Trigger notification on status change
   - Prevent duplicate approvals"
   ```

4. **Notification System**
   ```bash
   # AI Agent Prompt:
   "Build notification system:
   - Notification model (user_id, type, message, is_read)
   - Create notification on file upload (to superadmins in same division)
   - Create notification on approval/rejection (to uploader)
   - Get user notifications endpoint
   - Mark notification as read
   - Delete notification"
   ```

5. **Audit Logging**
   ```bash
   # AI Agent Prompt:
   "Implement audit logging:
   - Log all file operations (upload, approve, reject, delete)
   - Log user login/logout
   - Store user_id, action, entity details, timestamp, IP
   - Audit log list endpoint with filters
   - Export audit logs to CSV"
   ```

#### Frontend Tasks
1. **File Upload Component**
   ```bash
   # AI Agent Prompt:
   "Create file upload interface:
   - Drag & drop file upload
   - File type validation (PDF, DOCX, XLSX)
   - Upload progress indicator
   - Multiple file selection
   - File metadata form (name, type, division, folder)
   - Success/error notifications
   - Preview uploaded file before submission"
   ```

2. **File Management UI**
   ```bash
   # AI Agent Prompt:
   "Build file management interface:
   - File list with table/grid view toggle
   - Sorting by name, date, size, status
   - Search and filter functionality
   - File preview modal
   - Download button
   - Edit metadata dialog
   - Delete confirmation dialog
   - Pagination controls
   - Recent files section"
   ```

3. **Approval Dashboard (Superadmin)**
   ```bash
   # AI Agent Prompt:
   "Create approval interface:
   - Pending files table
   - File preview in new tab
   - Approve/Reject action buttons
   - Rejection reason input dialog
   - Real-time status updates
   - Filter by division, date
   - Bulk approval capability (optional)
   - Notification badge for pending count"
   ```

4. **My Uploads Page**
   ```bash
   # AI Agent Prompt:
   "Build user upload history:
   - List of user's uploaded files
   - Status indicators (pending/approved/rejected)
   - Rejection reason display
   - Filter by status
   - Reupload capability for rejected files"
   ```

5. **Notification System UI**
   ```bash
   # AI Agent Prompt:
   "Create notification UI:
   - Notification bell icon with unread count
   - Notification dropdown panel
   - Mark as read functionality
   - Click to navigate to related entity
   - Clear all notifications
   - Real-time notification updates (polling or WebSocket)"
   ```

#### Integration
- Test file upload flow with approval workflow
- Verify notifications are sent correctly
- Test file preview and download
- Validate permission-based access to approval features

---

### **PHASE 3: Division & Folder Structure** (Priority 3)
**Estimated Time:** 5-7 days

#### Backend Tasks
1. **Division Management**
   ```bash
   # AI Agent Prompt:
   "Implement division CRUD:
   - Division model already exists
   - Create division endpoint
   - List divisions with user count
   - Update division
   - Delete division (check for dependencies)
   - Division access control (user can only see own division)
   - Superadmin can manage divisions"
   ```

2. **Folder Hierarchy System**
   ```bash
   # AI Agent Prompt:
   "Create hierarchical folder system:
   - Folder model with parent_folder_id for hierarchy
   - Create folder (root or sub-folder)
   - Get folder tree structure (recursive query)
   - Get folder contents (files + subfolders)
   - Update folder (rename, move)
   - Delete folder (cascade or prevent if has content)
   - Folder path computation (e.g., /HR/Policies/2024)
   - Search folders by name within division"
   ```

3. **Folder-File Relationship**
   ```bash
   # AI Agent Prompt:
   "Link files to folders:
   - Update file upload to require folder_id
   - Move file between folders
   - Get all files in folder (including subfolders option)
   - Folder statistics (file count, total size)
   - Validate folder belongs to same division as file"
   ```

#### Frontend Tasks
1. **Division Management UI**
   ```bash
   # AI Agent Prompt:
   "Create division management:
   - Division list page
   - Create/Edit division form dialog
   - Delete confirmation
   - Division card showing stats (users, files, folders)
   - Search divisions
   - Permission-based action visibility"
   ```

2. **Folder Tree Component**
   ```bash
   # AI Agent Prompt:
   "Build folder tree navigation:
   - Hierarchical folder tree view (collapsible)
   - Folder icons with expand/collapse
   - Current folder highlight
   - Right-click context menu (create, rename, delete)
   - Drag-and-drop to move folders (optional)
   - Breadcrumb trail for current location
   - Create subfolder button"
   ```

3. **Folder Management UI**
   ```bash
   # AI Agent Prompt:
   "Create folder operations interface:
   - Folder list with grid/list view
   - Create folder dialog
   - Rename folder inline or dialog
   - Move folder between divisions (superadmin only)
   - Delete folder with warning if contains files
   - Folder details panel (name, path, created date, file count)"
   ```

4. **Integration with File Management**
   ```bash
   # AI Agent Prompt:
   "Update file management to use folders:
   - File upload requires folder selection
   - Display files within selected folder
   - Move file to different folder
   - Folder selector component (tree or dropdown)
   - Update file list to show folder path
   - Navigate between folders seamlessly"
   ```

#### Integration
- Test folder hierarchy (create, nested folders, move)
- Verify division isolation (users can't access other divisions)
- Test file upload to specific folders
- Validate folder deletion with cascading rules

---

### **PHASE 4: AI Chat Integration (RAGFlow)** (Priority 4)
**Estimated Time:** 5-7 days

#### Backend Tasks
1. **RAGFlow Service Integration**
   ```bash
   # AI Agent Prompt:
   "Create RAGFlow integration service:
   - HTTP client for RAGFlow API (using httpx or requests)
   - Configuration for RAGFlow endpoint and API key
   - Function to create knowledge base for each division
   - Function to upload document to RAGFlow after approval
   - Function to delete document from RAGFlow
   - Function to create chat session
   - Function to send message and get response
   - Error handling and retry logic
   - Refer to RAGFlow API docs: https://www.ragflow.io/docs/http_api_reference"
   ```

2. **Document Ingestion Pipeline**
   ```bash
   # AI Agent Prompt:
   "Implement document ingestion after file approval:
   - On file approval, extract text from PDF/DOCX/XLSX
   - Send document to RAGFlow via API
   - Store RAGFlow document_id in file record
   - Handle ingestion errors (log and notify)
   - Division-based knowledge base isolation
   - Queue system for async processing (optional)"
   ```

3. **Chat API Endpoints**
   ```bash
   # AI Agent Prompt:
   "Create chat endpoints:
   - Create new chat session (POST /chat/sessions)
   - Get user's chat sessions (GET /chat/sessions)
   - Get chat messages for session (GET /chat/sessions/{id}/messages)
   - Send message to AI (POST /chat/sessions/{id}/messages)
   - Delete chat session (DELETE /chat/sessions/{id})
   - Division-based document filtering in RAGFlow queries"
   ```

4. **Document-Aware Response Formatting**
   ```bash
   # AI Agent Prompt:
   "Format AI responses with source citations:
   - Parse RAGFlow response for source documents
   - Link source documents to file records in database
   - Format response to include document names/links
   - Handle cases where no relevant documents found
   - Reject queries trying to access other division's documents"
   ```

#### Frontend Tasks
1. **Chat Interface**
   ```bash
   # AI Agent Prompt:
   "Build chat UI:
   - Chat window with message list
   - Message bubbles (user vs assistant styling)
   - Chat input with send button
   - Loading indicator while waiting for response
   - Display source documents as clickable links
   - Auto-scroll to latest message
   - Error message display
   - Using shadcn/ui components (ScrollArea, Card)"
   ```

2. **Chat History Sidebar**
   ```bash
   # AI Agent Prompt:
   "Create chat history panel:
   - List of user's previous chat sessions
   - Session titles (auto-generated or user-defined)
   - New chat button
   - Delete chat button with confirmation
   - Switch between chat sessions
   - Search chat history
   - Sort by date"
   ```

3. **Document Source Display**
   ```bash
   # AI Agent Prompt:
   "Show document sources in chat:
   - Display source documents below AI response
   - Clickable links to view/download source files
   - Highlight which documents were used
   - File metadata tooltip (name, date, type)"
   ```

4. **Chat Page Layout**
   ```bash
   # AI Agent Prompt:
   "Design chat page:
   - Split layout: chat history sidebar + main chat window
   - Responsive design (collapsible sidebar on mobile)
   - Header with current chat title
   - Footer with input area
   - Settings button for chat preferences (optional)"
   ```

#### Integration
- Test document upload and RAGFlow ingestion
- Verify AI responses use only division-specific documents
- Test chat session management (create, delete, switch)
- Validate source document citations
- Test error handling (RAGFlow API failures)

---

### **PHASE 5: User & Role Management (Superadmin)** 
**Estimated Time:** 4-5 days

#### Backend Tasks
1. **User Management Endpoints**
   ```bash
   # AI Agent Prompt:
   "Create user management (superadmin only):
   - List users with pagination and filters (division, role, status)
   - Get user details
   - Create user (assign role and division)
   - Update user (change role, division, activate/deactivate)
   - Delete user (soft delete recommended)
   - Search users by name, email, username
   - Log all user management actions in audit log"
   ```

2. **Role & Permission Management**
   ```bash
   # AI Agent Prompt:
   "Implement role management:
   - List roles with permission counts
   - Create role with permissions assignment
   - Update role (change permissions)
   - Delete role (prevent if assigned to users)
   - Get role details with permissions list
   - List all available permissions grouped by module
   - Validate permission assignments"
   ```

3. **Division Assignment Validation**
   ```bash
   # AI Agent Prompt:
   "Add division constraints:
   - Superadmin can only manage users in their own division
   - Validate user assignments stay within division
   - Prevent cross-division data access in all endpoints
   - Log division access attempts"
   ```

#### Frontend Tasks
1. **User Management Dashboard**
   ```bash
   # AI Agent Prompt:
   "Build user management UI:
   - User table with columns: name, email, role, division, status
   - Add user button and form dialog
   - Edit user inline or dialog
   - Delete user confirmation
   - Activate/Deactivate toggle
   - Search and filter by role, division, status
   - Pagination controls
   - Using shadcn/ui Table, Dialog, Select components"
   ```

2. **Role Management UI**
   ```bash
   # AI Agent Prompt:
   "Create role management interface:
   - Role list table
   - Create/Edit role form with permissions checklist
   - Permission grouped by module (Division, Folder, File, etc.)
   - Action checkboxes (Create, Browse, Edit, Delete, Search, Approve)
   - Superadmin flag toggle
   - Delete role with validation
   - Role assignment user count display"
   ```

3. **User Form with Role & Division Selection**
   ```bash
   # AI Agent Prompt:
   "Design user creation/edit form:
   - Form fields: username, email, password, full name
   - Role dropdown (fetch from API)
   - Division dropdown (fetch from API)
   - Active status toggle
   - Form validation (email format, password strength)
   - Password confirmation field
   - Submit with loading state"
   ```

#### Integration
- Test user CRUD operations
- Verify role-based permission assignments work
- Test division isolation (superadmin can't create users in other divisions)
- Validate audit logging for user/role changes

---

### **PHASE 6: Polish, Testing & Documentation**
**Estimated Time:** 5-7 days

#### Backend Tasks
1. **API Documentation**
   ```bash
   # AI Agent Prompt:
   "Generate comprehensive API documentation:
   - Ensure all endpoints have proper OpenAPI schemas
   - Add request/response examples
   - Document authentication requirements
   - Group endpoints by feature
   - Add error response documentation
   - Export to Markdown or HTML"
   ```

2. **Error Handling & Validation**
   ```bash
   # AI Agent Prompt:
   "Improve error handling:
   - Consistent error response format
   - Custom exception classes for common errors
   - Validation error messages for all endpoints
   - HTTP status code standardization
   - Logging of all errors to file/console"
   ```

3. **Performance Optimization**
   ```bash
   # AI Agent Prompt:
   "Optimize backend performance:
   - Add database indexes on frequently queried fields
   - Implement query optimization (eager loading)
   - Add caching for frequently accessed data (optional)
   - Optimize file upload/download with streaming
   - Connection pooling for database"
   ```

4. **Testing**
   ```bash
   # AI Agent Prompt:
   "Create automated tests:
   - Unit tests for services (auth, file, approval)
   - API endpoint tests with pytest and TestClient
   - Test authentication and authorization
   - Test file upload and approval workflow
   - Test database transactions and rollback
   - Mock RAGFlow API calls for testing"
   ```

#### Frontend Tasks
1. **UI/UX Polish**
   ```bash
   # AI Agent Prompt:
   "Enhance user interface:
   - Consistent spacing, fonts, colors using Tailwind
   - Add loading skeletons for data fetching
   - Smooth transitions and animations
   - Empty states with helpful messages
   - Error boundaries for crash handling
   - Accessibility improvements (keyboard navigation, ARIA labels)
   - Mobile responsiveness check"
   ```

2. **Error Handling & Feedback**
   ```bash
   # AI Agent Prompt:
   "Improve error handling:
   - Global error handler for API calls
   - User-friendly error messages
   - Toast notifications using sonner
   - Retry logic for failed requests
   - Offline detection and messaging
   - Form validation error display"
   ```

3. **Performance Optimization**
   ```bash
   # AI Agent Prompt:
   "Optimize frontend performance:
   - Lazy loading for large components
   - Image optimization
   - Code splitting by route
   - Debounce search inputs
   - Virtualization for long lists (optional)
   - Minimize bundle size"
   ```

4. **Testing**
   ```bash
   # AI Agent Prompt:
   "Add frontend tests:
   - Component tests with React Testing Library
   - Integration tests for key user flows
   - E2E tests with Playwright (optional)
   - Test login flow
   - Test file upload and approval
   - Test chat functionality"
   ```

5. **User Documentation**
   ```bash
   # AI Agent Prompt:
   "Create user manual:
   - Screenshot-based guide for each feature
   - Step-by-step instructions for common tasks
   - FAQ section
   - Troubleshooting guide
   - Video tutorials (optional)"
   ```

#### Integration
- Full system testing with real data
- Cross-browser testing
- Security audit (SQL injection, XSS, CSRF)
- Load testing (optional)
- UAT (User Acceptance Testing) with stakeholders

---

## 📡 API Endpoints Specification

### Authentication
```
POST   /api/v1/auth/login              - Login user
POST   /api/v1/auth/logout             - Logout user
POST   /api/v1/auth/refresh            - Refresh access token
GET    /api/v1/auth/me                 - Get current user info
```

### Users (Superadmin only)
```
GET    /api/v1/users                   - List users (paginated, filtered)
POST   /api/v1/users                   - Create user
GET    /api/v1/users/{id}              - Get user details
PUT    /api/v1/users/{id}              - Update user
DELETE /api/v1/users/{id}              - Delete user
GET    /api/v1/users/search            - Search users
```

### Roles (Superadmin only)
```
GET    /api/v1/roles                   - List roles
POST   /api/v1/roles                   - Create role
GET    /api/v1/roles/{id}              - Get role with permissions
PUT    /api/v1/roles/{id}              - Update role
DELETE /api/v1/roles/{id}              - Delete role
GET    /api/v1/permissions             - List all permissions
```

### Divisions
```
GET    /api/v1/divisions               - List divisions (user sees only own)
POST   /api/v1/divisions               - Create division
GET    /api/v1/divisions/{id}          - Get division details
PUT    /api/v1/divisions/{id}          - Update division
DELETE /api/v1/divisions/{id}          - Delete division
```

### Folders
```
GET    /api/v1/folders                 - List folders in division
POST   /api/v1/folders                 - Create folder
GET    /api/v1/folders/{id}            - Get folder details
PUT    /api/v1/folders/{id}            - Update folder
DELETE /api/v1/folders/{id}            - Delete folder
GET    /api/v1/folders/{id}/tree       - Get folder hierarchy
GET    /api/v1/folders/{id}/contents   - Get folder contents (files + subfolders)
```

### Files
```
GET    /api/v1/files                   - List files (paginated, filtered, sorted)
POST   /api/v1/files/upload            - Upload file (multipart)
GET    /api/v1/files/{id}              - Get file metadata
PUT    /api/v1/files/{id}              - Update file metadata
DELETE /api/v1/files/{id}              - Delete file
GET    /api/v1/files/{id}/download     - Download file
GET    /api/v1/files/{id}/preview      - Preview file content
GET    /api/v1/files/recent            - Get recent files
GET    /api/v1/files/search            - Search files
GET    /api/v1/files/my-uploads        - Get user's uploaded files
```

### Approvals (Superadmin only)
```
GET    /api/v1/approvals/pending       - List pending files for approval
POST   /api/v1/approvals/{file_id}/approve   - Approve file
POST   /api/v1/approvals/{file_id}/reject    - Reject file with reason
GET    /api/v1/approvals/history       - Get approval history
```

### Chat
```
GET    /api/v1/chat/sessions           - Get user's chat sessions
POST   /api/v1/chat/sessions           - Create new chat session
GET    /api/v1/chat/sessions/{id}      - Get chat session details
DELETE /api/v1/chat/sessions/{id}      - Delete chat session
GET    /api/v1/chat/sessions/{id}/messages   - Get messages in session
POST   /api/v1/chat/sessions/{id}/messages   - Send message to AI
```

### Audit Logs (Superadmin only)
```
GET    /api/v1/audit-logs              - List audit logs (paginated, filtered)
GET    /api/v1/audit-logs/{id}         - Get log details
GET    /api/v1/audit-logs/export       - Export logs to CSV
```

### Notifications
```
GET    /api/v1/notifications           - Get user's notifications
PUT    /api/v1/notifications/{id}/read - Mark notification as read
DELETE /api/v1/notifications/{id}      - Delete notification
DELETE /api/v1/notifications/clear-all - Clear all notifications
```

---

## 🤖 RAGFlow Integration Guide

### RAGFlow API Endpoints (Reference)

Based on RAGFlow documentation: https://www.ragflow.io/docs/http_api_reference

**Key Endpoints to Use:**

1. **Create Knowledge Base**
   ```
   POST /api/v1/dataset
   Body: {
     "name": "Division_HR_KB",
     "description": "Knowledge base for HR division",
     "language": "Indonesian",
     "permission": "private"
   }
   ```

2. **Upload Document**
   ```
   POST /api/v1/dataset/{dataset_id}/document
   Body: multipart/form-data
   - file: binary file
   - metadata: JSON with file info
   ```

3. **Create Chat Session**
   ```
   POST /api/v1/chat
   Body: {
     "dataset_ids": ["kb_id_1", "kb_id_2"],
     "name": "User Chat Session"
   }
   ```

4. **Send Message**
   ```
   POST /api/v1/chat/{chat_id}/message
   Body: {
     "question": "User's question here",
     "stream": false
   }
   Response: {
     "answer": "AI response",
     "reference": {
       "chunks": [...],
       "doc_names": ["file1.pdf", "file2.docx"]
     }
   }
   ```

5. **Delete Document**
   ```
   DELETE /api/v1/dataset/{dataset_id}/document/{doc_id}
   ```

### Integration Strategy

1. **Division-Based Knowledge Bases**
   - Create one knowledge base per division in RAGFlow
   - Map division_id to RAGFlow dataset_id
   - Store mapping in database or config

2. **Document Ingestion Flow**
   ```
   File Approved → Extract Text → Upload to RAGFlow → Store RAGFlow doc_id
   ```

3. **Query Flow**
   ```
   User Question → Get User's Division → Query RAGFlow with division KB → Format Response
   ```

4. **Error Handling**
   - Handle RAGFlow API failures gracefully
   - Retry logic for transient errors
   - Log all RAGFlow API calls
   - Fallback message if AI unavailable

---

## 🧪 Testing Strategy

### Backend Testing

1. **Unit Tests**
   - Test individual service functions
   - Mock database calls
   - Test business logic

2. **Integration Tests**
   - Test API endpoints with TestClient
   - Test database operations
   - Test authentication flow

3. **Test Coverage**
   - Aim for >80% code coverage
   - Focus on critical paths (auth, file approval, RBAC)

### Frontend Testing

1. **Component Tests**
   - Test UI components in isolation
   - Test user interactions (clicks, inputs)

2. **Integration Tests**
   - Test complete user flows
   - Mock API responses

3. **E2E Tests (Optional)**
   - Test critical user journeys
   - Login → Upload → Approve → Chat

### Manual Testing Checklist

- [ ] User registration and login
- [ ] Role-based access control
- [ ] File upload all formats (PDF, DOCX, XLSX)
- [ ] File approval workflow
- [ ] Division isolation
- [ ] Folder hierarchy operations
- [ ] Chat functionality with document sources
- [ ] Notification delivery
- [ ] Audit log accuracy
- [ ] Mobile responsiveness
- [ ] Cross-browser compatibility

---

## 🚢 Deployment Considerations

### Backend Deployment

1. **Environment Setup**
   ```env
   # .env file
   DATABASE_URL=sqlite:///./ai_dms.db
   SECRET_KEY=your-secret-key-here
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=30
   RAGFLOW_API_URL=https://your-ragflow-instance.com/api/v1
   RAGFLOW_API_KEY=your-api-key
   UPLOAD_DIR=./uploads
   MAX_UPLOAD_SIZE=10485760  # 10MB in bytes
   ALLOWED_EXTENSIONS=pdf,docx,xlsx
   ```

2. **Production Server**
   - Use Uvicorn with Gunicorn for production
   - Setup reverse proxy (Nginx)
   - Enable HTTPS with SSL certificates
   - Configure CORS for frontend domain

3. **Database**
   - Regular SQLite backups
   - Consider migration to PostgreSQL for production scale

4. **File Storage**
   - Ensure upload directory has proper permissions
   - Consider cloud storage (S3, GCS) for scalability
   - Implement file size limits

### Frontend Deployment

1. **Build Optimization**
   ```bash
   npm run build
   ```

2. **Deployment Options**
   - Vercel (recommended for Next.js)
   - Netlify
   - Docker container
   - Static hosting + API server

3. **Environment Variables**
   ```env
   NEXT_PUBLIC_API_URL=https://api.yourdomain.com
   NEXT_PUBLIC_APP_NAME=AI DMS
   ```

### Docker Deployment (Optional)

```dockerfile
# Backend Dockerfile
FROM python:3.10-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```dockerfile
# Frontend Dockerfile
FROM node:18-alpine
WORKDIR /app
COPY package*.json .
RUN npm ci
COPY . .
RUN npm run build
CMD ["npm", "start"]
```

```yaml
# docker-compose.yml
version: '3.8'
services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./uploads:/app/uploads
      - ./ai_dms.db:/app/ai_dms.db
    environment:
      - DATABASE_URL=sqlite:///./ai_dms.db
      - RAGFLOW_API_URL=${RAGFLOW_API_URL}
      - RAGFLOW_API_KEY=${RAGFLOW_API_KEY}
  
  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    environment:
      - NEXT_PUBLIC_API_URL=http://localhost:8000
    depends_on:
      - backend
```

---

## 📝 AI Coding Agent Usage Tips

### For Claude Code / OpenCode / Kilocode / Cursor

1. **Break Down Tasks**
   - Give AI agent one phase at a time
   - Start with setup and models
   - Progressively build features

2. **Provide Context**
   - Share this planning document
   - Reference specific sections for each task
   - Include database schema when working on models

3. **Iterative Development**
   - Test each component before moving to next
   - Request code reviews for critical sections
   - Ask AI to explain complex logic

4. **Code Quality**
   - Request type hints for Python
   - Request TypeScript for frontend
   - Ask for comments on complex functions
   - Request error handling for all API calls

5. **Example Prompts**
   ```
   "Following the AI DMS Development Plan Phase 1, Backend Task 2: 
   Create SQLAlchemy models for User, Role, Permission, and Division 
   tables as specified in the database schema. Include proper 
   relationships and indexes."
   
   "Implement the file upload endpoint as specified in Phase 2, 
   Backend Task 1. Support multipart upload, validate file types 
   (PDF, DOCX, XLSX), and store files in the uploads directory with 
   metadata in the database."
   
   "Create the React component for file upload following Phase 2, 
   Frontend Task 1. Use shadcn/ui components, implement drag-and-drop, 
   show upload progress, and handle errors."
   ```

---

## 🎯 Success Metrics

### MVP Completion Checklist

**Phase 1: Foundation**
- [ ] Users can register and login
- [ ] JWT authentication works
- [ ] RBAC middleware protects routes
- [ ] Dashboard accessible for authenticated users

**Phase 2: File Management**
- [ ] Files can be uploaded (PDF, DOCX, XLSX)
- [ ] Superadmin receives notification on upload
- [ ] Superadmin can approve/reject files
- [ ] Uploader receives notification on approval/reject
- [ ] Files can be downloaded
- [ ] Audit logs record all file operations

**Phase 3: Organization**
- [ ] Divisions can be created
- [ ] Folders can be organized hierarchically
- [ ] Files are organized within folders
- [ ] Users only see their division's data

**Phase 4: AI Integration**
- [ ] Approved files are indexed in RAGFlow
- [ ] Users can chat with AI
- [ ] AI responses cite source documents
- [ ] AI respects division boundaries
- [ ] Chat history is saved

**Phase 5: Administration**
- [ ] Superadmin can create/edit/delete users
- [ ] Superadmin can manage roles and permissions
- [ ] Permission changes take effect immediately

**Phase 6: Quality**
- [ ] All features tested and working
- [ ] API documentation complete
- [ ] User manual created
- [ ] Error handling robust
- [ ] Performance acceptable

### Performance Targets
- Page load time: < 3 seconds
- File upload: < 10 seconds for 10MB file
- AI response time: < 5 seconds
- Supports 50+ concurrent users

---

## 📚 Additional Resources

### Documentation Links
- FastAPI: https://fastapi.tiangolo.com
- SQLAlchemy: https://docs.sqlalchemy.org
- Next.js: https://nextjs.org/docs
- shadcn/ui: https://ui.shadcn.com
- RAGFlow API: https://www.ragflow.io/docs/http_api_reference

### Learning Resources
- FastAPI Tutorial: https://fastapi.tiangolo.com/tutorial/
- React Query: https://tanstack.com/query/latest
- JWT Authentication: https://jwt.io/introduction

---

## 🤝 Support & Collaboration

### For Development Team
- Use this plan as the single source of truth
- Update as requirements change
- Document deviations from plan
- Share learnings and challenges

### For AI Coding Agents
- Reference specific sections when prompting
- Validate generated code against specifications
- Test thoroughly before moving to next phase
- Ask for clarifications when needed

---

**END OF DEVELOPMENT PLAN**

Good luck with your AI DMS project! 🚀

This plan is designed to be comprehensive yet flexible. Adapt it based on your team's 
specific needs and constraints. Remember: building iteratively and testing frequently 
is key to MVP success.
