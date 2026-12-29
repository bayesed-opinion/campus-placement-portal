// Sends the sign-in token with every request. An expired or invalid session returns to the login page.
async function api(path, { method = 'GET', body } = {}) {
    const headers = { Authorization: `Bearer ${localStorage.getItem('token') || ''}` };
    if (body && !(body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
        body = JSON.stringify(body);
    }
    const res = await fetch(path, { method, headers, body });
    if (res.status === 401) {
        signOut();
        throw new Error('Please sign in again.');
    }
    if (!res.ok) {
        const data = await res.json().catch(() => ({}));
        throw new Error(data.message || 'Something went wrong. Please try again.');
    }
    return res;
}

async function apiJson(path, options) {
    return (await api(path, options)).json();
}

function signOut() {
    localStorage.clear();
    router.push('/login');
}

async function saveFile(path, filename) {
    const url = URL.createObjectURL(await (await api(path)).blob());
    const link = document.createElement('a');
    link.href = url;
    link.download = filename;
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// A plain link cannot send the token, so the PDF is fetched first and then shown in the new tab.
async function openResume(studentId) {
    const tab = window.open('', '_blank');
    try {
        const url = URL.createObjectURL(await (await api(`/files/resumes/${studentId}`)).blob());
        tab.location = url;
        setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (error) {
        tab.close();
        throw error;
    }
}

async function exportCsv(role, filename) {
    const { task_id: id } = await apiJson(`/${role}/export-csv`, { method: 'POST' });
    for (let attempt = 0; attempt < 30; attempt++) {
        const { status } = await apiJson(`/${role}/export-status/${id}`);
        if (status === 'completed') return saveFile(`/files/exports/${id}`, filename);
        if (status === 'failed') break;
        await new Promise(resolve => setTimeout(resolve, 2000));
    }
    throw new Error('The export did not finish. Please try again later.');
}

// Home Page
const LandingPage = {
    template: `
    <div class="d-flex flex-column align-items-center justify-content-center vh-100 text-center">
        <h1 class="display-1 fw-bold text-white">Fischel - Simplifying Placements</h1>
        <p></p>
        <div class="d-grid gap-3 col-md-4">
            <router-link to="/register/company" class="btn btn-outline-light btn-lg fw-bold">Register as Company</router-link>
            <router-link to="/register/student" class="btn btn-outline-light btn-lg fw-bold">Register as Student</router-link>
            <router-link to="/login" class="btn btn-primary btn-lg mt-2 fw-bold shadow">Login</router-link>
        </div>
    </div>`
};

// Login Page
const Login = {
    data() { return { username: '', password: '', message: '', isError: false } },
    template: `
    <div class="d-flex align-items-center justify-content-center vh-100">
        <div class="card p-4 shadow" style="width: 400px;">
            <h3 class="text-center mb-4 text-white">Login to Fischel</h3>
            <div v-if="message" :class="['alert', isError ? 'alert-danger' : 'alert-success']">{{ message }}</div>
            <form @submit.prevent="handleLogin">
                <div class="mb-3 text-white"><label>Username</label><input v-model="username" class="form-control bg-dark text-white border-secondary" required></div>
                <div class="mb-3 text-white"><label>Password</label><input v-model="password" type="password" class="form-control bg-dark text-white border-secondary" required></div>
                <button class="btn btn-primary w-100 fw-bold">Login</button>
            </form>
            <div class="text-center mt-4">
                <p class="small mb-1 text-secondary text-white-50">Not yet registered?</p>
                <div class="d-flex justify-content-center gap-2">
                    <router-link to="/register/company" class="text-info small text-decoration-none fw-bold">Company Register</router-link>
                    <span class="text-white-50">|</span>
                    <router-link to="/register/student" class="text-info small text-decoration-none fw-bold">Student Register</router-link>
                </div>
            </div>
        </div>
    </div>`,
    methods: {
        async handleLogin() {
            try {
                const res = await fetch('/auth/login', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({username: this.username, password: this.password}) });
                const data = await res.json();
                if (res.ok) { localStorage.setItem('token', data.token); localStorage.setItem('role', data.role); this.$router.push('/' + data.role + '-dashboard'); }
                else { this.isError = true; this.message = data.message; }
            } catch (e) { this.isError = true; this.message = "Server connection failed."; }
        }
    }
};

// Student Registration Page
const RegisterStudent = {
    data() { return { form: { name: '', email: '', username: '', password: '', course: '', department: '', graduation_year: 2026, cgpa: 0, skills: '' }, message: '', isError: false } },
    template: `
    <div class="d-flex align-items-center justify-content-center vh-100 mt-5 pt-5 pb-5">
        <div class="card p-4 shadow" style="width: 550px;">
            <h3 class="text-center mb-4 text-white">Student Registration</h3>
            <div v-if="message" :class="['alert', isError ? 'alert-danger' : 'alert-success']">{{ message }}</div>
            <form @submit.prevent="handleRegister">
                <div class="row">
                    <div class="col-md-6 mb-2 text-white"><label>Full Name</label><input v-model="form.name" class="form-control bg-dark text-white border-secondary" required></div>
                    <div class="col-md-6 mb-2 text-white"><label>Username</label><input v-model="form.username" class="form-control bg-dark text-white border-secondary" required></div>
                </div>
                <div class="row">
                    <div class="col-md-6 mb-2 text-white"><label>Email</label><input v-model="form.email" type="email" class="form-control bg-dark text-white border-secondary" required></div>
                    <div class="col-md-6 mb-2 text-white"><label>Password</label><input v-model="form.password" type="password" class="form-control bg-dark text-white border-secondary" required></div>
                </div>
                <div class="row">
                    <div class="col-md-6 mb-2 text-white"><label>Course</label><input v-model="form.course" class="form-control bg-dark text-white border-secondary" required></div>
                    <div class="col-md-6 mb-2 text-white"><label>Department</label><input v-model="form.department" class="form-control bg-dark text-white border-secondary" required></div>
                </div>
                <div class="row">
                    <div class="col-md-6 mb-2 text-white"><label>Graduation Year</label><input v-model="form.graduation_year" type="number" class="form-control bg-dark text-white border-secondary" required></div>
                    <div class="col-md-6 mb-2 text-white"><label>CGPA</label><input v-model="form.cgpa" type="number" step="0.1" class="form-control bg-dark text-white border-secondary" required></div>
                </div>
                <div class="mb-3 text-white"><label>Skills</label><input v-model="form.skills" class="form-control bg-dark text-white border-secondary" placeholder="e.g. Python, SQL" required></div>
                <button class="btn btn-primary w-100 fw-bold shadow">Register</button>
            </form>
            <p class="mt-3 text-center small text-white-50">Already registered? <router-link to="/login" class="text-info">Login here</router-link></p>
        </div>
    </div>`,
    methods: {
        async handleRegister() {
            const res = await fetch('/auth/register/student', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(this.form) });
            const data = await res.json();
            if (res.ok) { this.isError = false; this.message = data.message; setTimeout(() => this.$router.push('/login'), 2000); }
            else { this.isError = true; this.message = data.message; }
        }
    }
};

// Company Registration Page
const RegisterCompany = {
    data() { return { form: { name: '', email: '', username: '', password: '', industry: '', location: '' }, message: '', isError: false } },
    template: `
    <div class="d-flex align-items-center justify-content-center vh-100">
        <div class="card p-4 shadow" style="width: 450px;">
            <h3 class="text-center mb-4 text-white">Company Registration</h3>
            <div v-if="message" :class="['alert', isError ? 'alert-danger' : 'alert-success']">{{ message }}</div>
            <form @submit.prevent="handleRegister">
                <div class="mb-2 text-white"><label>Company Name</label><input v-model="form.name" class="form-control bg-dark text-white border-secondary" required></div>
                <div class="row">
                    <div class="col-md-6 mb-2 text-white"><label>Username</label><input v-model="form.username" class="form-control bg-dark text-white border-secondary" required></div>
                    <div class="col-md-6 mb-2 text-white"><label>Email</label><input v-model="form.email" type="email" class="form-control bg-dark text-white border-secondary" required></div>
                </div>
                <div class="mb-2 text-white"><label>Password</label><input v-model="form.password" type="password" class="form-control bg-dark text-white border-secondary" required></div>
                <div class="row">
                    <div class="col-md-6 mb-2 text-white"><label>Industry</label><input v-model="form.industry" class="form-control bg-dark text-white border-secondary" required></div>
                    <div class="col-md-6 mb-2 text-white"><label>Location</label><input v-model="form.location" class="form-control bg-dark text-white border-secondary" required></div>
                </div>
                <button class="btn btn-primary w-100 mt-3 fw-bold">Register Company</button>
            </form>
            <p class="mt-3 text-center small text-white-50">Already registered? <router-link to="/login" class="text-info">Login here</router-link></p>
        </div>
    </div>`,
    methods: {
        async handleRegister() {
            const res = await fetch('/auth/register/company', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(this.form) });
            const data = await res.json();
            if (res.ok) { this.isError = false; this.message = data.message; setTimeout(() => this.$router.push('/login'), 3000); }
            else { this.isError = true; this.message = data.message; }
        }
    }
};

// Dashboard Page for Admin
const AdminDashboard = {
    data() {
        return {
            searchQuery: '', currentView: 'default', stats: {}, 
            companies: {pending:[], approved:[], blacklisted:[]},
            drives: {pending:[], approved:[], blacklisted:[]},
            students: [], applications: [], selectedHistory: []
        }
    },
    computed: {
        filterList() {
            return (list) => list.filter(i => 
                (i.name || i.title || i.company_name || '').toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                (i.industry || '').toLowerCase().includes(this.searchQuery.toLowerCase())
            );
        },
        filteredStudents() {
            const q = this.searchQuery.toLowerCase();
            return this.students.filter(s => s.name.toLowerCase().includes(q) || s.email.toLowerCase().includes(q) || s.id.toString() === q);
        }
    },
    template: `
    <div class="container-fluid pt-5 text-white">
        <div class="position-absolute top-0 end-0 p-3"><button @click="logout" class="btn btn-danger btn-sm px-4 shadow">Logout</button></div>
        <div v-if="currentView === 'default'" class="text-center vh-100 d-flex flex-column justify-content-center">
            <h1 class="display-3 fw-bold mb-4 text-white">Admin Dashboard</h1>
            <div class="d-flex justify-content-center gap-4 bg-dark p-3 rounded border border-secondary mb-5 shadow mx-auto">
                <span>Students: <strong>{{ stats.total_students }}</strong></span> | 
                <span>Companies: <strong>{{ stats.total_companies }}</strong></span> |
                <span>Drives: <strong>{{ stats.total_drives }}</strong></span> | 
                <span>Applications: <strong>{{ stats.total_applications }}</strong></span>
            </div>
            <div class="d-grid gap-3 d-md-flex justify-content-center">
                <button @click="loadCompanies" class="btn btn-outline-info px-4 fw-bold">Manage Companies</button>
                <button @click="loadDrives" class="btn btn-outline-info px-4 fw-bold">Manage Drives</button>
                <button @click="loadStudents" class="btn btn-outline-info px-4 fw-bold">Manage Students</button>
                <button @click="loadApplications" class="btn btn-outline-info px-4 fw-bold">Manage Applications</button>
            </div>
        </div>
        <div v-if="currentView === 'history'" class="p-4 mt-4">
            <div class="d-flex justify-content-between mb-4"><h2 class="text-white">Student Application History</h2><button @click="currentView='students'" class="btn btn-secondary btn-sm">Back</button></div>
            <table class="table table-dark border-secondary">
                <thead><tr><th>Company</th><th>Job Title</th><th>Status</th><th>Date</th></tr></thead>
                <tbody>
                    <tr v-for="h in selectedHistory"><td>{{h.company}}</td><td>{{h.title}}</td><td><span class="badge bg-primary">{{h.status}}</span></td><td>{{h.date}}</td></tr>
                    <tr v-if="selectedHistory.length === 0"><td colspan="4" class="text-center text-muted">No application history found.</td></tr>
                </tbody>
            </table>
        </div>
        <div v-if="currentView === 'drives'" class="p-4 mt-4">
             <div class="d-flex justify-content-between mb-4"><h2 class="text-white">Drive Management</h2><button @click="currentView='default'; searchQuery=''" class="btn btn-secondary btn-sm">Back</button></div>
             <h5 class="text-warning">Pending Approvals</h5>
             <table class="table table-dark table-sm mb-5">
                <thead><tr><th>Company</th><th>Title</th><th>Salary</th><th>Actions</th></tr></thead>
                <tbody><tr v-for="d in filterList(drives.pending)" :key="d.id">
                    <td>{{d.company_name}}</td><td>{{d.title}}</td><td>{{d.salary}} LPA</td>
                    <td><button @click="driveAction(d.id, 'approve')" class="btn btn-success btn-sm me-1">Approve</button><button @click="driveAction(d.id, 'reject')" class="btn btn-danger btn-sm">Reject</button></td>
                </tr></tbody>
             </table>
             <h5 class="text-success">Active Drives</h5>
             <table class="table table-dark table-sm mb-5">
                <thead><tr><th>Company</th><th>Title</th><th>Salary</th><th>Action</th></tr></thead>
                <tbody><tr v-for="d in filterList(drives.approved)" :key="d.id">
                    <td>{{d.company_name}}</td><td>{{d.title}}</td><td>{{d.salary}} LPA</td>
                    <td><button @click="driveAction(d.id, 'blacklist')" class="btn btn-danger btn-sm">Close Drive</button></td>
                </tr></tbody>
             </table>
             <h5 class="text-muted">Past Drives</h5>
             <table class="table table-dark table-sm">
                <thead><tr><th>Company</th><th>Title</th><th>Status</th></tr></thead>
                <tbody><tr v-for="d in filterList(drives.blacklisted)" :key="d.id">
                    <td>{{d.company_name}}</td><td>{{d.title}}</td><td>{{d.status}}</td>
                </tr></tbody>
             </table>
        </div>
        <div v-if="currentView === 'apps'" class="p-4 mt-4">
             <div class="d-flex justify-content-between mb-4"><h2 class="text-white">All Applications</h2><button @click="currentView='default'" class="btn btn-secondary btn-sm">Back</button></div>
             <table class="table table-dark border-secondary">
                 <thead><tr><th>Student</th><th>Company</th><th>Role</th><th>Status</th><th>Action</th></tr></thead>
                 <tbody><tr v-for="a in applications" :key="a.id">
                     <td>{{a.student}}</td><td>{{a.company}}</td><td>{{a.role}}</td><td><span class="badge bg-info">{{a.status}}</span></td>
                     <td><button v-if="a.status !== 'cancelled by admin'" @click="cancelApp(a.id)" class="btn btn-danger btn-sm">Cancel</button></td>
                 </tr></tbody>
             </table>
        </div>
        <div v-if="currentView === 'students'" class="p-4 mt-4">
            <div class="d-flex justify-content-between mb-4"><h2 class="text-white">Student Management</h2><button @click="currentView='default'; searchQuery=''" class="btn btn-secondary btn-sm">Back</button></div>
            <input v-model="searchQuery" class="form-control mb-4 bg-dark text-white border-secondary" placeholder="Search by name, ID, or email...">
            <table class="table table-dark table-hover border-secondary">
                <thead><tr><th>ID</th><th>Name</th><th>Email</th><th>CGPA</th><th>Dept</th><th>Actions</th></tr></thead>
                <tbody><tr v-for="s in filteredStudents" :key="s.id">
                    <td>{{s.id}}</td><td>{{s.name}}</td><td>{{s.email}}</td><td>{{s.cgpa}}</td><td>{{s.dept}}</td>
                    <td>
                        <button @click="viewHistory(s.id)" class="btn btn-info btn-sm me-1">History</button>
                        <button @click="studentAction(s.id, s.active ? 'blacklist':'activate')" :class="s.active ? 'btn-warning':'btn-success'" class="btn btn-sm">{{s.active?'Blacklist':'Restore'}}</button>
                    </td>
                </tr></tbody>
            </table>
        </div>
        <div v-if="currentView === 'companies'" class="p-4 mt-4">
            <div class="d-flex justify-content-between mb-4"><h2 class="text-white">Company Management</h2><button @click="currentView='default'; searchQuery=''" class="btn btn-secondary btn-sm">Back</button></div>
            <input v-model="searchQuery" class="form-control mb-4 bg-dark text-white border-secondary" placeholder="Search by name or industry...">
            <h5 class="text-warning">Pending Approvals</h5>
            <table class="table table-dark table-sm mb-4">
                <thead><tr><th>Name</th><th>Industry</th><th>Location</th><th>Action</th></tr></thead>
                <tbody><tr v-for="c in filterList(companies.pending)" :key="c.id"><td>{{c.name}}</td><td>{{c.industry}}</td><td>{{c.location}}</td><td><button @click="companyAction(c.id, 'approve')" class="btn btn-success btn-sm me-1">Approve</button> <button @click="companyAction(c.id, 'reject')" class="btn btn-danger btn-sm">Reject</button></td></tr></tbody>
            </table>
            <h5 class="text-success">Approved Companies</h5>
            <table class="table table-dark table-sm mb-4">
                <thead><tr><th>Name</th><th>Industry</th><th>Location</th><th>Action</th></tr></thead>
                <tbody><tr v-for="c in filterList(companies.approved)" :key="c.id"><td>{{c.name}}</td><td>{{c.industry}}</td><td>{{c.location}}</td><td><button @click="companyAction(c.id, 'blacklist')" class="btn btn-warning btn-sm">Blacklist</button></td></tr></tbody>
            </table>
            <h5 class="text-danger">Blacklisted Companies</h5>
            <table class="table table-dark table-sm border-secondary">
                <thead><tr><th>Name</th><th>Email</th><th>Location</th><th>Action</th></tr></thead>
                <tbody><tr v-for="c in filterList(companies.blacklisted)" :key="c.id"><td>{{c.name}}</td><td>{{c.email}}</td><td>{{c.location}}</td><td><button @click="companyAction(c.id, 'activate')" class="btn btn-outline-success btn-sm">Restore</button></td></tr></tbody>
            </table>
        </div>
    </div>`,
    methods: {
        async fetchStats() { this.stats = await apiJson('/admin/stats'); },
        async loadCompanies() { this.companies = await apiJson('/admin/companies'); this.currentView = 'companies'; },
        async loadDrives() { this.drives = await apiJson('/admin/drives'); this.currentView = 'drives'; },
        async loadStudents() { this.students = await apiJson('/admin/students'); this.currentView = 'students'; },
        async loadApplications() { this.applications = await apiJson('/admin/applications'); this.currentView = 'apps'; },
        async viewHistory(id) { this.selectedHistory = await apiJson(`/admin/student/history/${id}`); this.currentView = 'history'; },
        async cancelApp(id) { if (confirm("Cancel this application?")) { await api(`/admin/application/cancel/${id}`, { method: 'POST' }); await this.loadApplications(); } },
        async companyAction(id, action) { await api(`/admin/company/action/${id}`, { method: 'POST', body: { action } }); await this.loadCompanies(); await this.fetchStats(); },
        async driveAction(id, action) { await api(`/admin/drive/action/${id}`, { method: 'POST', body: { action } }); await this.loadDrives(); await this.fetchStats(); },
        async studentAction(id, action) { await api(`/admin/student/action/${id}`, { method: 'POST', body: { action } }); await this.loadStudents(); },
        logout() { signOut(); }
    },
    mounted() { this.fetchStats(); }
};

// Dashboard Page for Company
const CompanyDashboard = {
    data() {
        return {
            company: { name: '', status: '' }, 
            stats: { job_postings: 0, applications: 0, shortlisted: 0, placed: 0 },
            drives: [], applicants: [], selectedDrive: null, currentView: 'default',
            newDrive: {title:'', salary:'', cgpa_requirement:0, experience:0, skills:'', deadline:'', description:''}
        }
    },
    template: `
    <div class="container-fluid pt-5 text-white">
        <div class="position-absolute top-0 end-0 p-3" style="z-index: 1050;"><button @click="logout" class="btn btn-danger btn-sm px-4 fw-bold shadow">Logout</button></div>
        <div v-if="company.status === 'pending'" class="text-center vh-100 d-flex flex-column justify-content-center">
            <div class="card p-5 mx-auto border-warning shadow-lg" style="max-width: 600px;">
                <h2 class="text-warning">Registration Pending</h2>
                <p class="mt-3 text-white">Your account is currently under review by the University Admin.</p>
            </div>
        </div>
        <div v-else-if="company.status === 'approved'" class="px-4">
            <div v-if="currentView === 'default'" class="text-center vh-100 d-flex flex-column justify-content-center">
                <h1 class="display-3 fw-bold mb-4 text-white">Welcome {{ company.name }}!</h1>
                <div class="d-flex justify-content-center gap-4 bg-dark p-3 rounded border border-secondary mb-5 shadow mx-auto">
                    <span>Jobs: <strong>{{ stats.job_postings }}</strong></span> | <span>Shortlisted: <strong>{{ stats.shortlisted }}</strong></span> | <span>Placed: <strong>{{ stats.placed }}</strong></span>
                </div>
                <div class="d-flex justify-content-center gap-3">
                    <button @click="loadDrives" class="btn btn-outline-info px-4 fw-bold">Manage Job Postings</button>
                    <button @click="currentView = 'post'" class="btn btn-outline-info px-4 fw-bold">Post Placement Drive</button>
                    <button @click="exportCSV" class="btn btn-outline-info px-4 fw-bold">Export Recruitment Data (CSV)</button>
                </div>
            </div>
            <div v-if="currentView === 'details'" class="p-4 mt-4">
                 <div class="d-flex justify-content-between mb-4"><h2 class="text-white">Applicants: {{selectedDrive.title}}</h2><button @click="currentView='manage'" class="btn btn-secondary btn-sm">Back</button></div>
                 <table class="table table-dark table-hover border-secondary">
                    <thead><tr><th>Student</th><th>CGPA</th><th>Exp</th><th>Skills</th><th>Resume</th><th>Status</th><th>Actions</th></tr></thead>
                    <tbody><tr v-for="a in applicants" :key="a.id">
                        <td>{{a.name}}</td><td>{{a.cgpa}}</td><td>{{a.exp}} Yrs</td><td>{{a.skills}}</td>
                        <td><button v-if="a.has_resume" @click="openResume(a.student_id)" class="btn btn-link btn-sm text-info fw-bold">View PDF</button><span v-else class="text-muted">N/A</span></td>
                        <td><span class="badge bg-secondary">{{a.status}}</span></td>
                        <td>
                            <button v-if="a.status==='applied'" @click="updateApp(a.id, 'shortlisted')" class="btn btn-primary btn-sm me-1">Shortlist</button>
                            <div v-if="a.status==='shortlisted'" class="d-flex flex-column gap-1">
                                <input type="date" v-model="a.tempDate" class="form-control form-control-sm bg-dark text-white border-secondary" required>
                                <button @click="scheduleInt(a.id, a.tempDate)" class="btn btn-info btn-sm">Set Date</button>
                            </div>
                            <button v-if="a.status==='interview'" @click="updateApp(a.id, 'offered')" class="btn btn-success btn-sm me-1">Offer</button>
                            <button v-if="a.status!=='rejected' && a.status!=='placed' && a.status!=='cancelled by admin' && a.status!=='shortlisted'" @click="rejectApp(a.id)" class="btn btn-danger btn-sm mt-1">Reject</button>
                        </td>
                    </tr></tbody>
                 </table>
            </div>
            <div v-if="currentView === 'manage'" class="p-4 mt-4">
                <div class="d-flex justify-content-between mb-4"><h2 class="text-white">Job Posting History</h2><button @click="currentView='default'" class="btn btn-secondary btn-sm">Back</button></div>
                <table class="table table-dark table-hover border-secondary">
                    <thead><tr><th>Title</th><th>Status</th><th>Applicants</th><th>Actions</th></tr></thead>
                    <tbody><tr v-for="d in drives" :key="d.id">
                        <td>{{d.title}}</td><td><span :class="d.status==='approved'?'badge bg-success':'badge bg-danger'">{{d.status}}</span></td>
                        <td>{{d.applicants_count}}</td>
                        <td>
                            <button @click="viewApplicants(d)" class="btn btn-info btn-sm me-1">View Details</button>
                            <button v-if="d.status==='approved'" @click="closeJob(d.id)" class="btn btn-warning btn-sm">Close Job</button>
                        </td>
                    </tr></tbody>
                </table>
            </div>
            <div v-if="currentView === 'post'" class="card p-4 mx-auto mt-5 shadow" style="max-width: 800px;">
                <div class="d-flex justify-content-between mb-4"><h3 class="text-white">Post a Placement Drive</h3><button @click="currentView='default'" class="btn btn-sm btn-secondary">Back</button></div>
                <form @submit.prevent="handlePostDrive">
                    <div class="row">
                        <div class="col-md-6 mb-3 text-white"><label>Job Title</label><input v-model="newDrive.title" class="form-control bg-dark text-white border-secondary" required></div>
                        <div class="col-md-6 mb-3 text-white"><label>Salary (LPA)</label><input v-model="newDrive.salary" type="number" class="form-control bg-dark text-white border-secondary" required></div>
                        <div class="col-md-6 mb-3 text-white"><label>Min CGPA</label><input v-model="newDrive.cgpa_requirement" type="number" step="0.1" class="form-control bg-dark text-white border-secondary" required></div>
                        <div class="col-md-6 mb-3 text-white"><label>Experience (Yrs)</label><input v-model="newDrive.experience" type="number" class="form-control bg-dark text-white border-secondary" required></div>
                        <div class="col-md-6 mb-3 text-white"><label>Deadline</label><input v-model="newDrive.deadline" type="date" class="form-control bg-dark text-white border-secondary" required></div>
                        <div class="col-md-6 mb-3 text-white"><label>Skills</label><input v-model="newDrive.skills" class="form-control bg-dark text-white border-secondary" required placeholder="Python, SQL, etc."></div>
                        <div class="col-12 mb-3 text-white"><label>Description</label><textarea v-model="newDrive.description" class="form-control bg-dark text-white border-secondary" rows="3"></textarea></div>
                    </div>
                    <button class="btn btn-primary w-100 fw-bold shadow">Post Job Posting</button>
                </form>
            </div>
        </div>
    </div>`,
    methods: {
        openResume,
        async fetchDashboard() { this.company = await apiJson('/company/dashboard-data'); this.stats = this.company.stats; },
        async loadDrives() { this.drives = await apiJson('/company/my-drives'); this.currentView = 'manage'; },
        async viewApplicants(drive) { this.selectedDrive = drive; this.applicants = await apiJson(`/company/drive-applicants/${drive.id}`); this.currentView = 'details'; },
        async updateApp(id, status, feedback = '', schedule = '') {
            await api(`/company/application/action/${id}`, { method: 'POST', body: { status, feedback, schedule } });
            await this.viewApplicants(this.selectedDrive);
            await this.fetchDashboard();
        },
        async rejectApp(id) { const f = prompt("Reason for rejection:"); if (f) await this.updateApp(id, 'rejected', f); },
        async scheduleInt(id, selectedDate) {
            if (!selectedDate) { alert("Please select a date."); return; }
            await this.updateApp(id, 'interview', '', selectedDate);
        },
        async closeJob(id) { await api(`/company/drive/close/${id}`, { method: 'POST' }); await this.loadDrives(); },
        async handlePostDrive() {
            const { message } = await apiJson('/company/create-drive', { method: 'POST', body: this.newDrive });
            alert(message);
            this.currentView = 'default';
            await this.fetchDashboard();
        },
        async exportCSV() { await exportCsv('company', 'recruitment-history.csv'); },
        logout() { signOut(); }
    },
    mounted() { this.fetchDashboard(); }
};

// Dashboard Page for Student
const StudentDashboard = {
    data() {
        return {
            student: { stats: { active_drives: 0, applied_jobs: 0 }, profile: {}, name: '' }, 
            drives: [], apps: [], searchQuery: '', currentView: 'default',
            resumeFile: null, dummyDoc: null
        }
    },
    computed: {
        filteredDrives() {
            const q = this.searchQuery.toLowerCase();
            return this.drives.filter(d => d.company_name.toLowerCase().includes(q) || d.title.toLowerCase().includes(q) || (d.skills || '').toLowerCase().includes(q));
        }
    },
    template: `
    <div class="container-fluid pt-5 text-white">
        <div class="position-absolute top-0 end-0 p-3 no-print"><button @click="logout" class="btn btn-danger btn-sm shadow">Logout</button></div>
        <div v-if="dummyDoc" class="vh-100 d-flex flex-column align-items-center justify-content-center position-fixed top-0 start-0 w-100" style="background:rgba(0,0,0,0.95); z-index:2000;">
            <div id="printable-area" class="card p-5 text-center text-white border-light shadow-lg" style="max-width: 600px;">
                <div class="mb-4">
                    <h2 class="text-success fw-bold">{{dummyDoc.title}}</h2>
                    <hr class="border-secondary">
                </div>
                <p class="h5 mt-3 text-white">Dear <strong>{{student.name}}</strong>,</p>
                <p class="my-4 text-white">{{dummyDoc.msg}}</p>
                <div class="bg-dark p-3 rounded border border-secondary mb-4 text-start">
                    <p class="mb-1 text-white"><strong>Company:</strong> {{dummyDoc.company}}</p>
                    <p class="mb-1 text-white"><strong>Position:</strong> {{dummyDoc.job}}</p>
                    <p class="mb-0 text-white"><strong>Package:</strong> {{dummyDoc.salary}} LPA</p>
                </div>
                <div class="no-print mt-4 d-flex gap-3 justify-content-center">
                    <button @click="dummyDoc = null" class="btn btn-secondary px-4 fw-bold shadow">Close</button>
                    <button @click="downloadPDF" class="btn btn-success px-4 fw-bold shadow">Download PDF</button>
                </div>
            </div>
        </div>
        <div v-if="currentView === 'default'" class="text-center vh-100 d-flex flex-column justify-content-center">
            <h1 class="display-3 fw-bold mb-4 text-white">Welcome {{ student.name }}!</h1>
            <div class="d-flex justify-content-center gap-4 bg-dark p-3 rounded border border-secondary mb-5 shadow mx-auto">
                <span>Active Drives: <strong>{{ student.stats.active_drives }}</strong></span> | <span>Applied: <strong>{{ student.stats.applied_jobs }}</strong></span>
            </div>
            <div class="d-flex justify-content-center gap-3">
                <button @click="loadDrives" class="btn btn-outline-info px-4 fw-bold">Browse Drives</button>
                <button @click="loadStatus" class="btn btn-outline-info px-4 fw-bold">My Status</button>
                <button @click="exportCSV" class="btn btn-outline-info px-4 fw-bold">Export History (CSV)</button>
                <button @click="currentView = 'profile'" class="btn btn-outline-info px-4 fw-bold">Update Profile</button>
            </div>
        </div>
        <div v-if="currentView === 'browse'" class="p-4 mt-4">
            <div class="d-flex justify-content-between mb-4"><h2 class="text-white">Placement Drives</h2><button @click="currentView='default'; searchQuery=''" class="btn btn-secondary btn-sm">Back</button></div>
            <input v-model="searchQuery" class="form-control mb-4 bg-dark text-white border-secondary shadow-sm" placeholder="Search by company, role, or skills...">
            <div class="row"><div v-for="d in filteredDrives" class="col-md-4 mb-3" :key="d.id">
                <div class="card bg-dark border-secondary h-100 shadow">
                    <div class="card-body">
                        <h5 class="text-white">{{d.title}}</h5>
                        <p class="text-info fw-bold">{{d.company_name}}</p>
                        <p class="small text-white-50">{{d.desc}}</p>
                        <hr class="border-secondary">
                        <p class="small mb-1 text-white">Salary: <strong>{{d.salary}} LPA</strong> | CGPA Req: <strong>{{d.cgpa}}</strong></p>
                        <p class="small text-white">Experience: <strong>{{d.exp}} Yrs</strong> | Skills: <strong>{{d.skills}}</strong></p>
                        <button @click="apply(d.id)" class="btn btn-primary btn-sm w-100 mt-2 fw-bold">Apply Now</button>
                    </div>
                </div>
            </div></div>
        </div>
        <div v-if="currentView === 'status'" class="p-4 mt-4">
            <div class="d-flex justify-content-between mb-4"><h2 class="text-white">My Applications</h2><button @click="currentView='default'" class="btn btn-secondary btn-sm">Back</button></div>
            <div class="row"><div v-for="a in apps" class="col-md-6 mb-3" :key="a.id">
                <div class="card bg-dark border-secondary p-4 shadow h-100">
                    <h4 class="mb-1 text-white">{{a.job_title}}</h4>
                    <p class="text-info mb-2 fw-bold">{{a.company_name}}</p>
                    <span :class="['badge mb-3', a.status==='rejected' || a.status==='cancelled by admin' ? 'bg-danger' : 'bg-primary']">{{a.status}}</span>
                    <p class="small mb-2 text-white"><strong>Role Details:</strong> {{a.desc}}</p>
                    <p class="small mb-3 text-white">Salary: <strong>{{a.salary}} LPA</strong> | Skills: <strong>{{a.skills}}</strong></p>
                    <div v-if="a.feedback" class="alert alert-warning p-2 small mt-2 fw-bold text-dark">Feedback: {{a.feedback}}</div>
                    <div v-if="a.interview_schedule" class="alert alert-info p-2 small mt-2 fw-bold text-dark">Interview: {{a.interview_schedule}}</div>
                    <div v-if="a.status === 'offered'" class="mt-3 d-flex gap-2">
                        <button @click="viewDoc('OFFER LETTER', 'We are delighted to extend you a formal offer.', a)" class="btn btn-info btn-sm fw-bold">View Offer</button>
                        <button @click="respondOffer(a.id, true)" class="btn btn-success btn-sm fw-bold">Accept</button>
                        <button @click="respondOffer(a.id, false)" class="btn btn-danger btn-sm fw-bold">Reject</button>
                    </div>
                    <div v-if="a.status === 'placed'" class="mt-3">
                        <button @click="viewDoc('PLACEMENT CONFIRMATION', 'Your placement has been officially confirmed.', a)" class="btn btn-outline-success btn-sm w-100 fw-bold">View Placement Confirmation</button>
                    </div>
                </div>
            </div></div>
        </div>
        <div v-if="currentView === 'profile'" class="card p-4 mx-auto mt-5 shadow" style="max-width: 650px;">
            <div class="d-flex justify-content-between mb-4">
                <h3 class="text-white">Update Profile & Resume</h3>
                <div>
                    <button @click="currentView='default'" class="btn btn-secondary btn-sm">Back</button>
                </div>
            </div>
            <form @submit.prevent="saveProfile">
                <div class="row">
                    <div class="col-md-6 mb-2 text-white"><label>Full Name</label><input v-model="student.name" class="form-control bg-dark text-white border-secondary"></div>
                    <div class="col-md-6 mb-2 text-white"><label>Email</label><input v-model="student.email" class="form-control bg-dark text-white border-secondary"></div>
                    <div class="col-md-6 mb-2 text-white"><label>Course</label><input v-model="student.profile.course" class="form-control bg-dark text-white border-secondary"></div>
                    <div class="col-md-6 mb-2 text-white"><label>Dept</label><input v-model="student.profile.dept" class="form-control bg-dark text-white border-secondary"></div>
                    <div class="col-md-6 mb-2 text-white"><label>CGPA</label><input v-model="student.profile.cgpa" type="number" step="0.1" class="form-control bg-dark text-white border-secondary"></div>
                    <div class="col-md-6 mb-2 text-white"><label>Experience (Yrs)</label><input v-model="student.profile.exp" type="number" class="form-control bg-dark text-white border-secondary"></div>
                    <div class="col-12 mb-3 text-white"><label>Skills</label><input v-model="student.profile.skills" class="form-control bg-dark text-white border-secondary"></div>
                    <div class="col-12 mb-4 text-white">
                        <label class="text-warning mb-1">Upload Resume (PDF ONLY)</label>
                        <input type="file" @change="onFileChange" accept=".pdf" class="form-control bg-dark text-white border-secondary">
                    </div>
                </div>
                <button class="btn btn-primary w-100 fw-bold shadow">Save Changes</button>
            </form>
        </div>
    </div>`,
    methods: {
        async fetchDashboard() { this.student = await apiJson('/student/dashboard-data'); },
        async loadDrives() { this.drives = await apiJson('/student/drives'); this.currentView = 'browse'; },
        async loadStatus() { this.apps = await apiJson('/student/my-applications'); this.currentView = 'status'; },
        onFileChange(e) { this.resumeFile = e.target.files[0]; },
        async saveProfile() {
            if (this.resumeFile) {
                const body = new FormData();
                body.append('resume', this.resumeFile);
                await api('/student/upload-resume', { method: 'POST', body });
                this.resumeFile = null;
            }
            const { name, email, profile } = this.student;
            const { message } = await apiJson('/student/update-profile', { method: 'PUT', body: { ...profile, name, email } });
            alert(message);
            this.currentView = 'default';
            await this.fetchDashboard();
        },
        async apply(id) {
            const { message } = await apiJson(`/student/apply/${id}`, { method: 'POST' });
            alert(message);
            await this.fetchDashboard();
        },
        viewDoc(title, msg, app) { this.dummyDoc = { title, msg, job: app.job_title, company: app.company_name, salary: app.salary }; },
        downloadPDF() {
            window.print();
        },
        async exportCSV() { await exportCsv('student', 'placement-history.csv'); },
        async respondOffer(id, accept) { await api(`/student/offer-response/${id}`, { method: 'POST', body: { accept } }); await this.loadStatus(); },
        logout() { signOut(); }
    },
    mounted() { this.fetchDashboard(); }
};

// Defining Routes
const routes = [
    { path: '/', component: LandingPage },
    { path: '/login', component: Login },
    { path: '/register/student', component: RegisterStudent },
    { path: '/register/company', component: RegisterCompany },
    { path: '/admin-dashboard', component: AdminDashboard },
    { path: '/company-dashboard', component: CompanyDashboard },
    { path: '/student-dashboard', component: StudentDashboard }
];

// Setting up Vue App
const router = VueRouter.createRouter({ history: VueRouter.createWebHashHistory(), routes });
const app = Vue.createApp({
    data() { return { showAbout: false } },
    computed: { isDashboard() { return this.$route.path.includes('dashboard'); } }
});
app.config.errorHandler = error => { console.error(error); alert(error.message); };
app.use(router);
app.mount('#app');

