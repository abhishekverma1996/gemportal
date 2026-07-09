import { useEffect, useState } from 'react';
import { getFullApiUrl } from '@/lib/api-config';

type CompanyProfile = {
  company_name?: string;
  company_address?: string;
  company_profile_title?: string;
  gst_no?: string;
  pan_no?: string;
  udyam_no?: string;
  phone_no?: string;
  email_id?: string;
  minimum_local_content?: string;
  local_value_addition_location?: string;
  signatory_name?: string;
  authorized_person?: string;
  designation?: string;
  position_power_of_attorney?: string;
  logo_url?: string;
  signature_url?: string;
  min_avg_annual_turnover_3y?: number | string;
  oem_avg_turnover_3y?: number | string;
  years_of_experience?: number | string;
  is_government_seller?: boolean | string;
};

export default function CompanyDetailsPage() {
  const [form, setForm] = useState<CompanyProfile>({});
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const loadProfile = async () => {
      try {
        const token = localStorage.getItem('token');
        if (!token) return;
        const response = await fetch(getFullApiUrl('company-profile'), {
          headers: { Authorization: `Bearer ${token}` },
        });
        if (!response.ok) return;
        const payload = await response.json();
        if (payload?.data) {
          const profile = payload.data;
          const govRaw = profile?.is_government_seller;
          const govParsed =
            govRaw === true || govRaw === 1 || String(govRaw).toLowerCase() === 'true' || String(govRaw).toLowerCase() === 'yes'
              ? true
              : govRaw === false || govRaw === 0 || String(govRaw).toLowerCase() === 'false' || String(govRaw).toLowerCase() === 'no'
                ? false
                : '';
          setForm({ ...profile, is_government_seller: govParsed });
        }
      } catch {
        // ignore
      }
    };
    void loadProfile();
  }, []);

  const readAsDataUrl = (file: File, key: 'logo_url' | 'signature_url') => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = typeof reader.result === 'string' ? reader.result : '';
      setForm((prev) => ({ ...prev, [key]: result }));
    };
    reader.readAsDataURL(file);
  };

  const saveProfile = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setMessage(null);
    setError(null);
    try {
      const token = localStorage.getItem('token');
      const response = await fetch(getFullApiUrl('company-profile'), {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(form),
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || `Failed to save profile (${response.status})`);
      }
      setMessage('Company profile saved');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save profile');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-foreground">Company Bidding Details</h1>
        <p className="text-sm text-muted-foreground">
          Save company details once. These will auto-fill on the template page.
        </p>
      </div>

      <form onSubmit={saveProfile} className="rounded-2xl border bg-card p-4 shadow-sm space-y-4">
        <div className="grid gap-3 md:grid-cols-2">
          <input
            value={form.company_profile_title || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, company_profile_title: e.target.value }))}
            placeholder="Company Profile Title"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.company_name || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, company_name: e.target.value }))}
            placeholder="Company Name"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.gst_no || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, gst_no: e.target.value }))}
            placeholder="GST No"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.pan_no || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, pan_no: e.target.value }))}
            placeholder="PAN No"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.udyam_no || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, udyam_no: e.target.value }))}
            placeholder="UDYAM No"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.minimum_local_content || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, minimum_local_content: e.target.value }))}
            placeholder="Minimum Local Content"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.local_value_addition_location || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, local_value_addition_location: e.target.value }))}
            placeholder="Location of Local Value Addition"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.signatory_name || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, signatory_name: e.target.value }))}
            placeholder="Signatory Name"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.authorized_person || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, authorized_person: e.target.value }))}
            placeholder="Authorized Person"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.position_power_of_attorney || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, position_power_of_attorney: e.target.value }))}
            placeholder="Position (Power of Attorney)"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.designation || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, designation: e.target.value }))}
            placeholder="Designation"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.phone_no || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, phone_no: e.target.value }))}
            placeholder="Phone No"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.email_id || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, email_id: e.target.value }))}
            placeholder="Email Id"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            value={form.company_address || ''}
            onChange={(e) => setForm((prev) => ({ ...prev, company_address: e.target.value }))}
            placeholder="Company Address"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            type="number"
            min="0"
            step="0.01"
            value={form.min_avg_annual_turnover_3y ?? ''}
            onChange={(e) =>
              setForm((prev) => ({
                ...prev,
                min_avg_annual_turnover_3y: e.target.value,
              }))
            }
            placeholder="Min Avg Annual Turnover (3 Years) - Lakh"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            type="number"
            min="0"
            step="0.01"
            value={form.oem_avg_turnover_3y ?? ''}
            onChange={(e) =>
              setForm((prev) => ({
                ...prev,
                oem_avg_turnover_3y: e.target.value,
              }))
            }
            placeholder="OEM Avg Turnover (Last 3 Years) - Lakh"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <input
            type="number"
            min="0"
            step="1"
            value={form.years_of_experience ?? ''}
            onChange={(e) =>
              setForm((prev) => ({
                ...prev,
                years_of_experience: e.target.value,
              }))
            }
            placeholder="Years of Past Experience"
            className="w-full rounded-lg border border-border bg-background px-3 py-2 text-sm text-foreground"
          />
          <div className="w-full rounded-lg border border-border bg-background px-3 py-2">
            <label className="mb-1 block text-xs text-muted-foreground">Are You Government Seller?</label>
            <select
              value={
                form.is_government_seller === true
                  ? 'yes'
                  : form.is_government_seller === false
                    ? 'no'
                    : ''
              }
              onChange={(e) => {
                const v = e.target.value;
                setForm((prev) => ({
                  ...prev,
                  is_government_seller: v === 'yes' ? true : v === 'no' ? false : '',
                }));
              }}
              className="w-full rounded-md border border-border bg-background px-2 py-2 text-sm text-foreground"
            >
              <option value="">Select</option>
              <option value="yes">Yes</option>
              <option value="no">No</option>
            </select>
          </div>
          <div className="flex flex-col gap-2">
            <label className="text-xs text-muted-foreground">Logo (image file)</label>
            <input
              type="file"
              accept="image/*"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) readAsDataUrl(file, 'logo_url');
              }}
              className="text-sm"
            />
            {form.logo_url ? (
              <img src={form.logo_url} alt="Logo preview" className="h-12 w-auto rounded border border-border" />
            ) : null}
          </div>
          <div className="flex flex-col gap-2">
            <label className="text-xs text-muted-foreground">Signature (image file)</label>
            <input
              type="file"
              accept="image/*"
              onChange={(e) => {
                const file = e.target.files?.[0];
                if (file) readAsDataUrl(file, 'signature_url');
              }}
              className="text-sm"
            />
            {form.signature_url ? (
              <img src={form.signature_url} alt="Signature preview" className="h-12 w-auto rounded border border-border" />
            ) : null}
          </div>
        </div>

        <div className="flex items-center gap-3">
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center rounded-lg bg-primary px-4 py-2 text-sm font-semibold text-primary-foreground transition hover:opacity-90 disabled:cursor-not-allowed disabled:opacity-70"
          >
            {loading ? 'Saving...' : 'Save'}
          </button>
          {message ? <p className="text-sm text-emerald-600">{message}</p> : null}
          {error ? <p className="text-sm text-destructive">{error}</p> : null}
        </div>
      </form>
    </div>
  );
}
