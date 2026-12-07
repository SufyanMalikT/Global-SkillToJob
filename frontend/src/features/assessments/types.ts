export type AssessmentDifficulty = 'BEGINNER' | 'INTERMEDIATE' | 'ADVANCED' | 'EXPERT';
export type AssessmentStatus = 'DRAFT' | 'PUBLISHED' | 'ARCHIVED';
export type TaskType = 'MULTIPLE_CHOICE' | 'SHORT_ANSWER' | 'PRACTICAL_TEXT';
export type AttemptStatus = 'IN_PROGRESS' | 'EXPIRED';

export interface SkillSummary {
  id: string;
  name: string;
  category: string;
}

export interface TaskOption {
  id: string;
  text: string;
}

export interface EvaluationCriterion {
  id: string;
  task?: string;
  title: string;
  description: string;
  max_points: number;
  order: number;
  created_at?: string;
  updated_at?: string;
}

export interface CandidateTask {
  id: string;
  title: string;
  prompt: string;
  task_type: TaskType;
  order: number;
  points: number;
  options: TaskOption[];
  criteria: EvaluationCriterion[];
}

export interface CandidateAssessmentSummary {
  id: string;
  title: string;
  slug: string;
  description: string;
  skills: SkillSummary[];
  difficulty: AssessmentDifficulty;
  duration_minutes: number;
  max_attempts: number;
  passing_score: number;
  status: AssessmentStatus;
  task_count: number;
  attempts_used: number;
  active_attempt_id: string | null;
  published_at: string | null;
}

export interface CandidateAssessmentDetail extends CandidateAssessmentSummary {
  instructions: string;
  tasks: CandidateTask[];
}

export interface AttemptResponse {
  id: string;
  attempt: string;
  task_id: string;
  response_text: string;
  selected_option_id: string;
  last_saved_at: string;
  created_at: string;
  updated_at: string;
}

export interface AssessmentAttempt {
  id: string;
  assessment: string;
  assessment_title: string;
  candidate: string;
  attempt_number: number;
  status: AttemptStatus;
  started_at: string;
  expires_at: string;
  responses: AttemptResponse[];
  created_at: string;
  updated_at: string;
}

export interface SaveAttemptResponsePayload {
  task_id: string;
  response_text?: string;
  selected_option_id?: string;
}

export interface AdminTaskConfig {
  options?: TaskOption[];
  correct_option_id?: string;
  [key: string]: unknown;
}

export interface AdminTask {
  id: string;
  assessment: string;
  title: string;
  prompt: string;
  task_type: TaskType;
  order: number;
  points: number;
  config: AdminTaskConfig;
  criteria: EvaluationCriterion[];
  created_at: string;
  updated_at: string;
}

export interface AdminAssessmentSummary {
  id: string;
  title: string;
  slug: string;
  description: string;
  instructions: string;
  skills: SkillSummary[];
  difficulty: AssessmentDifficulty;
  duration_minutes: number;
  max_attempts: number;
  passing_score: number;
  status: AssessmentStatus;
  task_count: number;
  attempt_count: number;
  published_at: string | null;
  archived_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface AdminAssessmentDetail extends AdminAssessmentSummary {
  tasks: AdminTask[];
}

export interface AdminAssessmentPayload {
  title: string;
  description: string;
  instructions: string;
  skill_ids: string[];
  difficulty: AssessmentDifficulty;
  duration_minutes: number;
  max_attempts: number;
  passing_score: number;
}

export interface AdminTaskPayload {
  title: string;
  prompt: string;
  task_type: TaskType;
  order: number;
  points: number;
  config: AdminTaskConfig;
}

export interface AdminCriterionPayload {
  title: string;
  description: string;
  max_points: number;
  order: number;
}

export interface PaginatedResponse<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface AssessmentFilterParams {
  search?: string;
  skill?: string;
  difficulty?: AssessmentDifficulty | '';
  page?: number;
  status?: AssessmentStatus | '';
}
