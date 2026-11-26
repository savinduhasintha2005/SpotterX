import { Gym, User } from "./models";

export interface PlatformPlan {
  id: number;
  slug: string;
  name: string;
  description: string;
  price: number;
  currency: string;
  duration_days: number;
  member_limit: number;
  coach_limit: number;
  features: string[];
  is_active: boolean;
  sort_order: number;
  version: number;
}

export interface GymApplication {
  id: number;
  gym_id: number;
  owner_id: number;
  requested_plan_id: number;
  legal_name: string;
  registration_number: string;
  business_email: string;
  city: string;
  country: string;
  website: string;
  owner_statement: string;
  status: string;
  public_note: string;
  internal_note?: string;
  submitted_at: string;
  verified_at: string | null;
  requested_plan: PlatformPlan;
  version: number;
}

export interface GymSubscription {
  billing_price: number;
  billing_currency: string;
  billing_duration_days: number;
  id: number;
  gym_id: number;
  plan_id: number;
  status: string;
  effective_status: string;
  has_access: boolean;
  current_period_start: string | null;
  current_period_end: string | null;
  member_limit: number;
  coach_limit: number;
  public_note: string;
  version: number;
  plan: PlatformPlan;
}

export interface PaymentProof {
  id: number;
  invoice_id: number;
  gym_id: number;
  status: string;
  image_url: string;
  reference: string;
  size_bytes: number;
  uploaded_at: string;
  review_note: string;
}

export interface PlatformInvoice {
  id: number;
  invoice_number: string;
  gym_id: number;
  gym_name?: string;
  plan_id: number;
  plan_name: string;
  amount: number;
  currency: string;
  duration_days: number;
  member_limit: number;
  coach_limit: number;
  payment_url: string;
  instructions: string;
  status: string;
  due_at: string;
  is_overdue: boolean;
  created_at: string;
  decision_note: string;
  approved_at: string | null;
  proofs: PaymentProof[];
  version: number;
}

export interface GymDetail {
  gym: Gym;
  owner: User;
  application: GymApplication;
  subscription: GymSubscription;
  invoices: PlatformInvoice[];
  storage_ready: boolean;
}

export interface PlatformGym {
  id: number;
  name: string;
  city: string;
  owner_name: string;
  owner_email: string;
  avatar_seed: string;
  application_status: string;
  subscription_status: string;
  plan_name: string;
  submitted_at: string;
  member_count: number;
}

export interface PlatformOverview {
  total_gyms: number;
  active_gyms: number;
  pending_registrations: number;
  pending_payments: number;
  monthly_revenue: number;
  storage_ready: boolean;
  storage_driver: string;
}

export interface AuditEvent {
  id: number;
  gym_id: number | null;
  actor_id: number;
  actor_name: string;
  gym_name: string;
  action: string;
  reason: string;
  created_at: string;
  details: Record<string, unknown>;
}
