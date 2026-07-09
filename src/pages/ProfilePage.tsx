import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Checkbox } from '@/components/ui/checkbox';
import { Loader2, User, Mail, Building } from 'lucide-react';
import { useToast } from '@/hooks/use-toast';
import { PageTitle, SectionTitle, CardTitle as CustomCardTitle, BodyText, MutedText } from '@/lib/typography';

interface SellerProfile {
  username: string;
  email: string;
  isOEM: boolean;
  isAuthorizedReseller: boolean;
  isTrader: boolean;
  isServiceProvider: boolean;
}

const ProfilePage = () => {
  const [profile, setProfile] = useState<SellerProfile>({
    username: '',
    email: '',
    isOEM: false,
    isAuthorizedReseller: false,
    isTrader: false,
    isServiceProvider: false,
  });

  const [isSaving, setIsSaving] = useState(false);
  const [isLoading, setIsLoading] = useState(true);
  const { toast } = useToast();

  useEffect(() => {
    loadProfile();
  }, []);

  const loadProfile = async () => {
    try {
      const token = localStorage.getItem('token');
      if (!token) {
        console.error('No token found in localStorage');
        setIsLoading(false);
        return;
      }

      const res = await fetch(`/api/profile`, {
        headers: { 'Authorization': `Bearer ${token}` }
      });
      
      if (!res.ok) {
        console.error(`Failed to load profile: ${res.status} ${await res.text()}`);
        setIsLoading(false);
        return;
      }

      const data = await res.json();

      if (data.success && data.user) {
        setProfile({
          username: data.user.firstName ? `${data.user.firstName} ${data.user.lastName || ''}`.trim() : data.user.username || '',
          email: data.user.email || '',
          isOEM: data.user.isOEM || false,
          isAuthorizedReseller: data.user.isAuthorizedReseller || false,
          isTrader: data.user.isTrader || false,
          isServiceProvider: data.user.isServiceProvider || false,
        });
      } else {
        console.error('Profile API returned success=false or no user data');
      }
    } catch (err) {
      console.error('Failed to load profile', err);
    } finally {
      setIsLoading(false);
    }
  };

  const handleChange = (key: keyof SellerProfile, value: boolean) => {
    setProfile(prev => ({ ...prev, [key]: value }));
  };

  const handleSave = async () => {
    setIsSaving(true);
    try {
      const token = localStorage.getItem('token');
      if (!token) {
        toast({
          title: "Error",
          description: "Authentication token not found. Please log in again.",
          variant: "destructive",
        });
        return;
      }

      const response = await fetch(`/api/profile`, {
        method: 'POST',
        headers: { 
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${token}`
        },
        body: JSON.stringify({
          firstName: profile.username.split(' ')[0] || '',
          lastName: profile.username.split(' ').slice(1).join(' ') || '',
          email: profile.email,
          isOEM: profile.isOEM,
          isAuthorizedReseller: profile.isAuthorizedReseller,
          isTrader: profile.isTrader,
          isServiceProvider: profile.isServiceProvider,
        }),
      });

      if (response.ok) {
        toast({
          title: "Success",
          description: "Profile saved successfully!",
        });
      } else {
        const errorText = await response.text();
        console.error('Save profile error:', response.status, errorText);
        toast({
          title: "Error",
          description: "Failed to save profile. Please try again.",
          variant: "destructive",
        });
      }
    } catch (err) {
      console.error('Failed to save profile', err);
      toast({
        title: "Error",
        description: "Network error. Please try again.",
        variant: "destructive",
      });
    } finally {
      setIsSaving(false);
    }
  };

  if (isLoading) {
    return (
      <div className="p-6 max-w-3xl mx-auto flex justify-center items-center h-64">
        <div className="flex flex-col items-center">
          <Loader2 className="h-8 w-8 animate-spin text-primary" />
          <p className="mt-2 text-muted-foreground">Loading profile...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="p-6 max-w-3xl mx-auto space-y-8 bg-[var(--bg)] min-h-screen">
      {/* Header */}
      <div className="flex items-center gap-3">
        <div className="h-10 w-10 rounded-full bg-primary/10 flex items-center justify-center">
          <User className="h-5 w-5 text-primary" />
        </div>
        <div>
          <PageTitle>{profile.username || 'User'}</PageTitle>
          <BodyText>{profile.email || 'user@example.com'}</BodyText>
        </div>
      </div>

      {/* Basic Info */}
      <Card className="p-5 bg-[var(--card)] text-[var(--text)]">
        <CustomCardTitle className="flex items-center gap-2">
          <Mail className="h-5 w-5" />
          Basic Information
        </CustomCardTitle>
        <CardContent className="space-y-4 pt-4">
          <div>
            <label className="text-sm font-medium">Username</label>
            <Input value={profile.username} readOnly className="bg-[var(--bg)]" />
          </div>

          <div>
            <label className="text-sm font-medium">Email</label>
            <Input value={profile.email} readOnly className="bg-[var(--bg)]" />
          </div>
        </CardContent>
      </Card>

      {/* Seller Type */}
      <Card className="p-5 bg-[var(--card)] text-[var(--text)]">
        <CustomCardTitle className="flex items-center gap-2">
          <Building className="h-5 w-5" />
          Seller Type
        </CustomCardTitle>

        <CardContent className="space-y-4 pt-4">
          <MutedText>
            Select how you are registered on GeM.  
            This filters bids you are eligible for.
          </MutedText>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <CheckboxRow
              label="OEM (Original Equipment Manufacturer)"
              checked={profile.isOEM}
              onChange={v => handleChange('isOEM', v)}
            />
            <CheckboxRow
              label="Authorized Reseller"
              checked={profile.isAuthorizedReseller}
              onChange={v => handleChange('isAuthorizedReseller', v)}
            />
            <CheckboxRow
              label="Trader"
              checked={profile.isTrader}
              onChange={v => handleChange('isTrader', v)}
            />
            <CheckboxRow
              label="Service Provider"
              checked={profile.isServiceProvider}
              onChange={v => handleChange('isServiceProvider', v)}
            />
          </div>
        </CardContent>
      </Card>

      {/* Save */}
      <div className="flex justify-end">
        <Button onClick={handleSave} disabled={isSaving}>
          {isSaving ? (
            <>
              <Loader2 className="h-4 w-4 animate-spin mr-2" />
              Saving...
            </>
          ) : (
            'Save Profile'
          )}
        </Button>
      </div>
    </div>
  );
};

const CheckboxRow = ({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) => (
  <div className="flex items-start space-x-3">
    <Checkbox checked={checked} onCheckedChange={v => onChange(!!v)} />
    <span className="text-sm leading-snug">{label}</span>
  </div>
);

export default ProfilePage;