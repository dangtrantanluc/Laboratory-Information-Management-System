/**
 * m56 — đủ trường phiếu nhận mẫu BM 7.1.01: dòng mẫu, ô tick, lệ phí.
 * Tách khỏi types/index.ts (đã chạm trần kích thước).
 */
export type MethodBy = 'ribe' | 'customer' | 'other';
export type ResultLanguage = 'vi' | 'en';
export type ReturnMethod = 'direct' | 'mail' | 'email';

export interface IntakeFormOptions {
  method_by?: MethodBy[];
  method_other?: string | null;
  subcontract?: 'required' | 'not_required' | null;
  result_languages?: ResultLanguage[];
  result_fax?: boolean;
  return_methods?: ReturnMethod[];
  return_sample?: boolean;
}

/** Một dòng bảng mẫu trên phiếu — chữ tự do, ghi đúng như trên phiếu giấy. */
export interface IntakeSampleLine {
  id?: string;
  sample_name: string;
  quantity?: number | null;
  tests?: string | null;
  method?: string | null;
  description?: string | null;
}

export interface IntakeFormFields {
  /** Tên/loại mẫu chung của phiếu ("Hạt giống", "Mẫu đất") — cột TÊN MẪU của sổ. */
  sample_type?: string | null;
  form_options?: IntakeFormOptions | null;
  fax?: string | null;
  invoice_info?: string | null;
  mail_address?: string | null;
  recipient_info?: string | null;
  fee_amount?: string | null;
  advance_amount?: string | null;
  remaining_amount?: string | null;
  sample_lines?: IntakeSampleLine[];
  /** Bước mà "Quay lại bước trước" đưa phiếu về; null = không lùi được. */
  previous_status?: string | null;
}

export const METHOD_BY_LABELS: Record<MethodBy, string> = {
  ribe: 'Ribe',
  customer: 'Khách hàng',
  other: 'Khác',
};
export const RESULT_LANGUAGE_LABELS: Record<ResultLanguage, string> = {
  vi: 'Tiếng Việt',
  en: 'Tiếng Anh',
};
export const RETURN_METHOD_LABELS: Record<ReturnMethod, string> = {
  direct: 'Trả trực tiếp',
  mail: 'Thư',
  email: 'E-mail',
};
