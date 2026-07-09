import { useEffect, useState } from 'react';
import { MasterDataTable } from '@/components/dashboard/MasterDataTable';
import type { BidStats, MasterBid } from '@/types/bid';
import { getFullApiUrl } from '@/lib/api-config';

function mapToMasterBid(item: any): MasterBid {
  const matchedKeywords = String(item.matched_keywords || item.why_relevant || '')
    .split(',')
    .map((k) => k.trim())
    .filter(Boolean);

  return {
    bidNo: item.bid_no || 'N/A',
    keyword: item.keyword || 'N/A',
    matchedKeywords,
    score: item.score || 0,
    endDate: item.end_date || item.bid_end_datetime || 'N/A',
    documentLink: item.document_link || '',
    bidStartDate: item.bid_start_datetime || 'N/A',
    bidEndDateTime: item.bid_end_datetime || 'N/A',
    bidOpeningDateTime: item.bid_opening_datetime || 'N/A',
    emdAmount: item.emd_amount || 'N/A',
    epbgPercentage: item.epbg_percentage || 'N/A',
    bidOfferValidity: item.bid_offer_validity || 'N/A',
    ministryStateName: item.ministry_state_name || 'N/A',
    departmentName: item.department_name || 'N/A',
    organisationName: item.organisation_name || 'N/A',
    officeName: item.office_name || 'N/A',
    consigneeCity: item.consignee_city || '',
    totalQuantity: item.total_quantity || 'N/A',
    itemCategory: item.item_category || 'N/A',
    minAnnualTurnover: item.min_avg_annual_turnover || 'N/A',
    oemAnnualTurnover: item.oem_avg_turnover || 'N/A',
    yearsExperience: item.years_of_experience || 'N/A',
    mseRelaxation: item.mse_relaxation || 'N/A',
    startupRelaxation: item.startup_relaxation || 'N/A',
    documentsRequired: item.documents_required || 'N/A',
    showDocumentsToBidders: item.show_documents_to_all_bidders || 'N/A',
    minBidsForExtension: item.min_bids_to_disable_auto_extension || 'N/A',
    autoExtensionCount: item.number_of_auto_extension_count || 'N/A',
    bidToRaEnabled: item.bid_to_ra_enabled || 'N/A',
    raQualificationRule: item.ra_qualification_rule || 'N/A',
    typeOfBid: item.type_of_bid || 'N/A',
    technicalClarificationTime: item.tech_clarification_time || 'N/A',
    inspectionRequired: item.inspection_required || 'N/A',
    estimatedBidValue: item.estimated_bid_value || 'N/A',
    paymentTimelines: item.payment_timelines || 'N/A',
    durationOfEpbg: item.duration_of_epbg || 'N/A',
    boqTitle: item.boq_title || '',
    boqDetailDocument: item.boq_detail_document || '',
    specificationDocument: item.specification_document || '',
    buyerAddedBidSpecificAtc: item.buyer_added_bid_specific_atc || '',
    preBidDetail: item.pre_bid_detail || item.preBidDetail || '',
    additionalQualificationLinks:
      item.additional_qualification_links || item.additionalQualificationLinks || '',
    relevantCategories: item.gem_relevant_categories || item.relevant_categories_selected_for_notification || '',
    searchedResult: item.searched_result_generated_in_gemarpts || '',
    bidStatus: item.bid_status || 'Active',
    verificationStatus: item.verification_status || 'Verified',
    lastSeenDate: item.last_seen_date || '',
  };
}

export default function FavoritesPage() {
  const [favorites, setFavorites] = useState<MasterBid[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState('');

  useEffect(() => {
    const loadFavorites = async () => {
      try {
        setLoading(true);
        setError(null);
        const token = localStorage.getItem('token');
        const response = await fetch(getFullApiUrl('favorites?page=1&page_size=500'), {
          headers: { Authorization: `Bearer ${token}` },
        });

        if (!response.ok) {
          throw new Error(`Failed to fetch favorites (${response.status})`);
        }

        const payload = await response.json();
        const rows = Array.isArray(payload?.data) ? payload.data : [];
        setFavorites(rows.map(mapToMasterBid));
      } catch (e) {
        setError(e instanceof Error ? e.message : 'Failed to load favorites');
      } finally {
        setLoading(false);
      }
    };

    loadFavorites();
  }, []);

  if (loading) {
    return <p className="text-sm text-muted-foreground">Loading favorite bids...</p>;
  }

  if (error) {
    return <p className="text-sm text-destructive">{error}</p>;
  }

  const stats: BidStats = {
    relevantBids: favorites.length,
    newBidsToday: 0,
    extendedBids: 0,
    closingSoon: 0,
    boqBids: 0,
  };

  return (
    <MasterDataTable
      data={favorites}
      stats={stats}
      statusFilter={statusFilter}
      onStatusFilterChange={setStatusFilter}
    />
  );
}
