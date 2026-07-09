import { useMemo, useState, useEffect, type FocusEvent, type KeyboardEvent } from 'react';
import { getFullApiUrl } from '@/lib/api-config';
import { Download, Upload } from 'lucide-react';

type TemplateFormResponse = {
  success: boolean;
  templates: string[];
  tender: Record<string, any>;
  company_profile: Record<string, any>;
};
type CompanyProfileResponse = {
  success: boolean;
  data: Record<string, any>;
};

type ManualInputs = {
  company_name?: string;
  company_address?: string;
  company_profile_title?: string;
  gst_no?: string;
  pan_no?: string;
  udyam_no?: string;
  phone_no?: string;
  email_id?: string;
  minimum_local_content?: string;
  authorized_person?: string;
  signatory_name?: string;
  designation?: string;
  position_power_of_attorney?: string;
  authority_name?: string;
  authority_address?: string;
  tender_ref_no?: string;
  work_name?: string;
  date?: string;
  tender_date?: string;
  local_content_percent?: string;
  local_value_addition_location?: string;
  place?: string;
  logo?: string;
  signature?: string;
};

export default function TemplatesPage() {
  const [tenderId, setTenderId] = useState('');
  const [templates, setTemplates] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [missingFields, setMissingFields] = useState<string[]>([]);
  const [manual, setManual] = useState<ManualInputs>({});

  const token = useMemo(() => localStorage.getItem('token'), []);

  useEffect(() => {
    void loadTemplates();
    void loadCompanyProfile();
  }, []);

  const loadTemplates = async () => {
    setMissingFields([]);
    setError(null);
    setLoading(true);
    try {
      const response = await fetch(getFullApiUrl('templates'), {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || `Failed to load templates (${response.status})`);
      }
      const payload = await response.json();
      setTemplates(payload.templates || []);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load templates');
    } finally {
      setLoading(false);
    }
  };

  const loadCompanyProfile = async () => {
    try {
      const response = await fetch(getFullApiUrl('company-profile'), {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) return;
      const payload = (await response.json()) as CompanyProfileResponse;
      const profile = payload.data || {};
      setManual((prev) => ({
        ...prev,
        company_profile_title: profile.company_profile_title || prev.company_profile_title,
        company_name: profile.company_name || prev.company_name,
        company_address: profile.company_address || prev.company_address,
        authorized_person: profile.authorized_person || prev.authorized_person,
        signatory_name: profile.signatory_name || prev.signatory_name,
        designation: profile.designation || prev.designation,
        position_power_of_attorney: profile.position_power_of_attorney || prev.position_power_of_attorney,
        gst_no: profile.gst_no || prev.gst_no,
        pan_no: profile.pan_no || prev.pan_no,
        udyam_no: profile.udyam_no || prev.udyam_no,
        phone_no: profile.phone_no || prev.phone_no,
        email_id: profile.email_id || prev.email_id,
        minimum_local_content: profile.minimum_local_content || prev.minimum_local_content,
        local_value_addition_location: profile.local_value_addition_location || prev.local_value_addition_location,
        local_content_percent: profile.minimum_local_content || prev.local_content_percent,
        logo: profile.logo_url || prev.logo,
        signature: profile.signature_url || prev.signature,
      }));
    } catch {
      // ignore
    }
  };

  const loadTenderDetails = async () => {
    const id = tenderId.trim();
    if (!id) {
      setError('Please enter a tender id to load details.');
      return;
    }
    setError(null);
    setMissingFields([]);
    setLoading(true);
    try {
      const response = await fetch(getFullApiUrl(`template-form/${encodeURIComponent(id)}`), {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || `Failed to load tender details (${response.status})`);
      }
      const payload = (await response.json()) as TemplateFormResponse;
      setManual((prev) => ({
        ...prev,
        tender_ref_no: payload.tender?.bid_no || prev.tender_ref_no,
        work_name: payload.tender?.item_category || payload.tender?.boq_title || prev.work_name,
      }));
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load tender details');
    } finally {
      setLoading(false);
    }
  };

  const downloadFile = (blob: Blob, filename: string) => {
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    window.URL.revokeObjectURL(url);
  };

  const postAndDownload = async (endpoint: string, filename: string, templateName?: string) => {
    setError(null);
    setMissingFields([]);
    setLoading(true);
    try {
      const id = tenderId.trim();
      const response = await fetch(getFullApiUrl(endpoint), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          tender_id: id ? Number(id) : null,
          template_name: templateName || undefined,
          manual_inputs: manual,
          logo: manual.logo,
          signature: manual.signature,
          date: manual.date,
          position: manual.designation,
        }),
      });
      if (!response.ok) {
        const text = await response.text();
        const message = text || `Failed to generate template (${response.status})`;
        const missingMatch = message.match(/Missing required placeholders:\s*(.*)$/i);
        if (missingMatch?.[1]) {
          const fields = missingMatch[1].split(",").map((v) => v.trim()).filter(Boolean);
          setMissingFields(fields);
        } else if (message.includes("Missing required placeholders.")) {
          const parts = message.split("Missing required placeholders.")[1] || "";
          const groups = parts.split("|").map((g) => g.trim());
          const allFields = new Set<string>();
          groups.forEach((g) => {
            const idx = g.indexOf(":");
            if (idx >= 0) {
              g.slice(idx + 1).split(",").map((v) => v.trim()).filter(Boolean).forEach((f) => allFields.add(f));
            }
          });
          setMissingFields(Array.from(allFields));
        }
        throw new Error(message);
      }
      const blob = await response.blob();
      downloadFile(blob, filename);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to generate template');
    } finally {
      setLoading(false);
    }
  };

  const readAsDataUrl = (file: File, key: 'logo' | 'signature') => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = typeof reader.result === 'string' ? reader.result : '';
      setManual((prev) => ({ ...prev, [key]: result }));
    };
    reader.readAsDataURL(file);
  };

  const normalizeDateInput = (value: string) => {
    const trimmed = value.trim();
    if (!trimmed) return '';
    // Accept ddmmyyyy or dd/mm/yyyy or dd-mm-yyyy and normalize to dd/mm/yyyy.
    const digitsOnly = trimmed.replace(/\D/g, '');
    if (digitsOnly.length === 8) {
      const dd = digitsOnly.slice(0, 2);
      const mm = digitsOnly.slice(2, 4);
      const yyyy = digitsOnly.slice(4, 8);
      return `${dd}/${mm}/${yyyy}`;
    }
    const parts = trimmed.split(/[\/\-\.]/).map((p) => p.trim()).filter(Boolean);
    if (parts.length === 3 && parts[0].length <= 2 && parts[1].length <= 2 && parts[2].length === 4) {
      const dd = parts[0].padStart(2, '0');
      const mm = parts[1].padStart(2, '0');
      return `${dd}/${mm}/${parts[2]}`;
    }
    return trimmed;
  };

  const moveFocusToNextField = (current: HTMLInputElement) => {
    const container = current.closest('.template-input-grid') || current.closest('form') || document.body;
    const focusables = Array.from(
      container.querySelectorAll<HTMLInputElement>(
        'input:not([type="hidden"]):not([disabled]), textarea:not([disabled]), select:not([disabled]), button:not([disabled])'
      )
    ).filter((el) => el.offsetParent !== null);
    const index = focusables.indexOf(current);
    if (index >= 0 && index < focusables.length - 1) {
      focusables[index + 1].focus();
    }
  };

  const fieldLabelClass = 'mb-1 block text-xs font-medium text-muted-foreground';
  const inputBaseClass = 'w-full rounded-lg border bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-primary';

  const fieldClass = (key: keyof ManualInputs) =>
    `${inputBaseClass} ${missingFields.includes(key as string) ? 'border-destructive' : 'border-border'}`;

  const renderField = (
    label: string,
    key: keyof ManualInputs,
    placeholder = label,
    extraProps: Record<string, any> = {}
  ) => (
    <div>
      <label className={fieldLabelClass}>{label}</label>
      <input
        value={(manual[key] as string) || ''}
        onChange={(e) => setManual((prev) => ({ ...prev, [key]: e.target.value }))}
        placeholder={placeholder}
        className={fieldClass(key)}
        {...extraProps}
      />
    </div>
  );

  const renderUploadField = (label: string, key: 'logo' | 'signature', uploadText: string) => (
    <div className="flex flex-col gap-2">
      <label className={fieldLabelClass}>{label}</label>
      <label
        htmlFor={`${key}-upload`}
        className="flex min-h-[112px] cursor-pointer flex-col items-center justify-center rounded-lg border-2 border-dashed border-border p-4 text-center transition-colors hover:border-primary"
      >
        <Upload className="mb-2 h-5 w-5 text-muted-foreground" />
        <span className="text-xs text-muted-foreground">{uploadText}</span>
      </label>
      <input
        id={`${key}-upload`}
        type="file"
        accept="image/*"
        onChange={(e) => {
          const file = e.target.files?.[0];
          if (file) readAsDataUrl(file, key);
        }}
        className="hidden"
      />
      {manual[key] ? (
        <img src={manual[key]} alt={`${label} preview`} className="h-12 w-auto rounded border border-border object-contain" />
      ) : null}
    </div>
  );

  return (
    <div className="space-y-6">
      <div className="border-b border-border pb-4 mb-6">
        <h1 className="text-2xl font-semibold text-foreground">Bidding Template Generator</h1>
        <p className="text-sm text-muted-foreground">
          Load templates for a tender and generate PDFs. Missing placeholders will be validated on submit.
        </p>
      </div>

      <div className="space-y-4 rounded-xl border border-border bg-card p-4">
        <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
          <input
            value={tenderId}
            onChange={(e) => setTenderId(e.target.value)}
            placeholder="Tender ID (optional)"
            className="min-w-0 flex-1 rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground outline-none focus:border-primary"
          />
          <button
            type="button"
            disabled={loading}
            onClick={loadTenderDetails}
            className="inline-flex items-center justify-center rounded-lg border border-border px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-muted disabled:cursor-not-allowed disabled:opacity-70"
          >
            {loading ? 'Loading...' : 'Load Tender Details'}
          </button>
          <button
            type="button"
            disabled={loading}
            onClick={loadTemplates}
            className="inline-flex items-center justify-center rounded-lg bg-primary px-4 py-2 text-sm font-medium text-white transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-70"
          >
            {loading ? 'Loading...' : 'Load Templates'}
          </button>
        </div>
        {error ? <p className="text-sm text-destructive">{error}</p> : null}
      </div>

      <div className="rounded-xl border border-border bg-card p-6">
        <h2 className="mb-4 text-sm font-medium uppercase tracking-wide text-muted-foreground">Template Inputs</h2>
        <div className="template-input-grid grid gap-4 md:grid-cols-2">
          {renderField('Company Name', 'company_name')}
          {renderField('Trade Name', 'company_profile_title')}
          {renderField('GST Number', 'gst_no')}
          {renderField('PAN Number', 'pan_no')}
          {renderField('UDYAM Number', 'udyam_no')}
          {renderField('Minimum Local Content %', 'minimum_local_content')}
          {renderField('Place', 'place')}
          {renderField('Authorized Person Name', 'authorized_person')}
          {renderField('Designation', 'designation')}
          {renderField('Phone', 'phone_no')}
          {renderField('Email', 'email_id')}
          {renderField('Address', 'company_address')}
          {renderField('Authority Name', 'authority_name')}
          {renderField('Authority Address', 'authority_address')}
          {renderField('Tender Ref No', 'tender_ref_no')}
          {renderField('Work/Services Name', 'work_name')}
          {renderField('Date', 'date', 'Date (dd/mm/yyyy)', {
            onBlur: (e: FocusEvent<HTMLInputElement>) =>
              setManual((prev) => ({ ...prev, date: normalizeDateInput(e.target.value) })),
            onKeyDown: (e: KeyboardEvent<HTMLInputElement>) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                const value = normalizeDateInput((e.target as HTMLInputElement).value);
                setManual((prev) => ({ ...prev, date: value }));
                moveFocusToNextField(e.target as HTMLInputElement);
              }
            },
          })}
          {renderField('Tender Date', 'tender_date', 'Tender Date (dd/mm/yyyy)', {
            onBlur: (e: FocusEvent<HTMLInputElement>) =>
              setManual((prev) => ({ ...prev, tender_date: normalizeDateInput(e.target.value) })),
            onKeyDown: (e: KeyboardEvent<HTMLInputElement>) => {
              if (e.key === 'Enter') {
                e.preventDefault();
                const value = normalizeDateInput((e.target as HTMLInputElement).value);
                setManual((prev) => ({ ...prev, tender_date: value }));
                moveFocusToNextField(e.target as HTMLInputElement);
              }
            },
          })}
          {renderField('Signatory Name', 'signatory_name')}
          {renderField('Position (Power of Attorney)', 'position_power_of_attorney')}
          {renderField('Local Content %', 'local_content_percent')}
          {renderField('Local Value Addition Location', 'local_value_addition_location')}
          {renderUploadField('Signature', 'signature', 'Click to upload signature')}
          {renderUploadField('Logo', 'logo', 'Click to upload logo')}
        </div>
      </div>

      <div className="space-y-4 rounded-xl border border-border bg-card p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="font-semibold text-foreground">Templates</h2>
          <button
            type="button"
            disabled={loading || templates.length === 0}
            onClick={() => void postAndDownload('generate-all-templates', 'all_templates.zip')}
            className="inline-flex items-center rounded-lg border border-border px-3 py-1.5 text-sm font-medium text-foreground transition-colors hover:bg-muted disabled:cursor-not-allowed disabled:opacity-60"
          >
            Download All
          </button>
        </div>
        {templates.length === 0 ? (
          <p className="text-sm text-muted-foreground">No templates loaded yet.</p>
        ) : (
          <div className="divide-y divide-border">
            {templates.map((tpl) => (
              <div key={tpl} className="flex items-center justify-between gap-4 py-3 last:border-0">
                <span className="truncate text-sm font-medium text-foreground">
                  {tpl
                    .replace(/\.html$/i, '')
                    .replace(/_/g, ' ')
                    .replace(/\b\w/g, (m) => m.toUpperCase())}
                </span>
                <button
                  type="button"
                  disabled={loading}
                  onClick={() =>
                    void postAndDownload('generate-template', tpl.replace('.html', '.pdf'), tpl)
                  }
                  className="inline-flex cursor-pointer items-center gap-1.5 text-sm font-medium text-primary hover:underline disabled:opacity-60"
                >
                  <Download className="h-4 w-4" />
                  Download
                </button>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
