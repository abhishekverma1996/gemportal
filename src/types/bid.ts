// Type definitions for GeM Bid data

export interface AllBid {
  keyword: string;
  bidNo: string;
  score: number;
  whyRelevant: string;
  documentLink: string;
  endDate: string;
  bidStatus?: string;
  verificationStatus?: string;
  emdAmount?: string;
  inspectionRequired?: string;
  eligibleSellerTypes?: string;
  lastSeenDate?: string;
  createdDate?: string;
  matchedKeywords?: string[];
  eligibilityReason?: string;
  confidence?: string;
}

export interface MasterBid {
  bidNo: string;
  keyword: string;
  matchedKeywords?: string[];
  score: number;
  endDate: string;
  documentLink: string;
  bidStartDate: string;
  bidEndDateTime: string;
  bidOpeningDateTime: string;
  emdAmount: string;
  epbgPercentage: string;
  bidOfferValidity: string;
  ministryStateName: string;
  departmentName: string;
  organisationName: string;
  officeName: string;
  consigneeCity?: string;
  totalQuantity: string;
  itemCategory: string;
  minAnnualTurnover: string;
  oemAnnualTurnover: string;
  yearsExperience: string;
  mseRelaxation: string;
  startupRelaxation: string;
  documentsRequired: string;
  showDocumentsToBidders: string;
  minBidsForExtension: string;
  autoExtensionCount: string;
  bidToRaEnabled: string;
  raQualificationRule: string;
  typeOfBid: string;
  technicalClarificationTime: string;
  inspectionRequired: string;
  estimatedBidValue: string;
  paymentTimelines: string;
  durationOfEpbg: string;
  boqTitle?: string;
  boqDetailDocument?: string;
  specificationDocument?: string;
  buyerAddedBidSpecificAtc?: string;
  preBidDetail?: string;
  additionalQualificationLinks?: string;
  participationRestrictedToGovernmentSeller?: string;
  relevantCategories?: string;
  searchedResult?: string;
  bidStatus?: string;
  verificationStatus?: string;
  lastSeenDate?: string;
  createdDate?: string;
  extensionCount?: number;
}

export interface BidStats {
  relevantBids: number;
  newBidsToday: number;
  extendedBids: number;
  closingSoon: number;
  boqBids: number;
}

export type TabType = 'dashboard' | 'scan' | 'all-bids' | 'relevant-bids' | 'new-bids' | 'extended-bids' | 'closing-soon' | 'master-data' | 'my-bids';
