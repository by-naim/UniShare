export interface CourseSummary {
  id: number;
  code: string;
  name: string;
  semester: number;
  credits: number;
  display_order?: number;
  year?: number;
  term?: number;
}

export interface CategorySummary {
  id: number;
  name: string;
}

export interface Course {
  id: number;
  code: string;
  name: string;
  semester: number;
  credits: number;
  display_order: number;
  year: number;
  term: number;
  description: string | null;
  resource_count: number;
}

export interface ResourceSummary {
  id: number;
  title: string;
  description: string | null;
  original_filename: string;
  mime_type: string;
  file_size: number | null;
  created_at: string;
  download_count: number;
}

export interface CourseDetail extends Course {
  resources: ResourceSummary[];
}

export interface Category {
  id: number;
  name: string;
  description: string | null;
  resource_count: number;
}

export interface Resource {
  id: number;
  title: string;
  description: string | null;
  course_id: number;
  category_id: number;
  original_filename: string;
  mime_type: string;
  file_size: number | null;
  created_at: string;
  download_count: number;
  course: CourseSummary | null;
  category: CategorySummary | null;
}

export interface PaginatedResources {
  items: Resource[];
  total: number;
  limit: number;
  offset: number;
}

export interface ResourceQueryParams {
  q?: string;
  semester?: number;
  course_id?: number;
  category_id?: number;
  limit?: number;
  offset?: number;
}

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
}

export interface SubmissionCreateResponse {
  id: number;
  title: string;
  status: string;
  message: string;
}

export interface User {
  id: number;
  name: string;
  email: string;
  role: 'student' | 'admin';
}

export interface LoginResponse {
  token: string;
  user: User;
}


export interface Submission {
  id: number;
  title: string;
  description: string | null;
  course: CourseSummary | null;
  category: CategorySummary | null;
  original_filename: string;
  contributor_name: string | null;
  status: 'pending' | 'approved' | 'rejected';
  rejection_reason: string | null;
  created_at: string;
  reviewed_at: string | null;
}
export interface PaginatedSubmissions {
  items: Submission[];
  total: number;
  offset: number;
  limit: number;
}
