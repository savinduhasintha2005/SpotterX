// These interfaces describe the JSON sent by the FastAPI backend.
export type UserRole = "platform_admin" | "owner" | "coach" | "member";
export type PortalRole = Exclude<UserRole, "platform_admin">;

export interface User {
  id: number;
  gym_id: number | null;
  avatar_seed: string;
  avatar_style: string;
  can_access_gym: boolean;
  subscription_status: string | null;
  member_limit?: number;
  coach_limit?: number;
  platform_plan_name?: string;
  name: string;
  email: string;
  role: UserRole;
  phone: string;
  is_active: boolean;
  joined_on: string;
}

export interface LoginResult {
  access_token: string;
  token_type: string;
  user: User;
}

export interface PageResult<T> {
  items: T[];
  total: number;
}

export interface Gym {
  id: number;
  name: string;
  address: string;
  contact_phone: string;
  description: string;
  currency: string;
  member_limit: number;
}

export interface Branch extends Gym {
  city: string;
  application_status: string;
  subscription_status: string;
  can_access_gym: boolean;
  platform_plan_name: string;
  member_count: number;
  coach_count: number;
  is_current: boolean;
}

export interface Member extends User {
  user_id: number;
  coach_id: number;
  coach_name: string;
  membership_plan_id: number;
  plan_name: string;
  plan_price: number;
  age: number;
  height_cm: number;
  weight_kg: number;
  target_weight_kg: number;
  fitness_goal: string;
  start_date: string;
  renewal_date: string;
  bmi: number;
  membership_status: string;
  payment_status: string;
  monthly_visits: number;
  consistency: number;
  completed_workouts: number;
  scheduled_workouts: number;
  weight_change: number;
}

export interface Coach extends User {
  specialty: string;
  bio: string;
  member_count: number;
}

export interface MemberOption {
  id: number;
  name: string;
  fitness_goal: string;
  membership_plan_id: number;
  renewal_date: string;
  plan_price: number;
  plan_name: string;
  duration_days: number;
  last_period_end: string | null;
}

export interface MembershipPlan {
  id: number;
  name: string;
  price: number;
  duration_days: number;
  description: string;
  is_active: boolean;
}

export interface Payment {
  id: number;
  member_id: number;
  member_name: string;
  member_avatar_seed?: string;
  amount: number;
  paid_on: string;
  period_start: string;
  period_end: string;
  method: string;
  reference: string;
  receipt_number: string;
}

export interface Exercise {
  id?: number;
  name: string;
  demo_key?: string;
  sets: number;
  reps: string;
  rest_seconds: number;
  instructions: string;
}

export interface CompletedSet {
  exercise_id: number;
  set_number: number;
  actual_reps: number;
  weight_kg: number;
}

export interface ExercisePackForm {
  title: string;
  category: string;
  duration_minutes: number;
  notes: string;
  exercises: Exercise[];
}

export interface ExercisePack extends ExercisePackForm {
  id: number | string;
  is_starter: boolean;
}

export interface Workout {
  id: number;
  member_id: number;
  member_name: string;
  member_avatar_seed?: string;
  coach_name: string;
  title: string;
  category: string;
  scheduled_date: string;
  duration_minutes: number;
  notes: string;
  exercises: Exercise[];
  completed_sets: CompletedSet[];
  total_sets: number;
  completion_percent: number;
  completed: boolean;
  exercise_count?: number;
  started?: boolean;
  revised_from_id?: number | null;
}

export interface ProgressEntry {
  id: number;
  recorded_on: string;
  weight_kg: number;
  height_cm: number;
  bmi: number;
  notes: string;
}

export interface Attendance {
  id: number;
  member_id: number;
  member_name: string;
  member_avatar_seed?: string;
  visit_date: string;
  checked_in_at: string;
}

export interface AppNotification {
  id: number;
  title: string;
  message: string;
  kind: string;
  is_read: boolean;
  created_at: string;
}

export interface ScheduleRequest {
  id: number;
  member_id: number;
  member_name: string;
  member_avatar_seed?: string;
  goal: string;
  days_per_week: number;
  notes: string;
  status: string;
  created_at: string;
}

export interface Ticket {
  id: number;
  subject: string;
  message: string;
  user_name: string;
  status: string;
  reply: string;
  created_at: string;
}

export interface ChartPoint {
  label: string;
  value: number;
  date?: string;
}

export interface Dashboard {
  member_profile?: Member | null;
  metrics: Record<string, number>;
  weekly_attendance: ChartPoint[];
  revenue_history: ChartPoint[];
  recent_payments: Payment[];
  recent_members: Member[];
  upcoming_workouts: Workout[];
}
