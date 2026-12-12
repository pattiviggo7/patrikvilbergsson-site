// Company websites for the explainer's popular companies (projects/explainer/companies.js),
// used only to fetch each company's logo (its site icon). A test checks that every popular
// ticker has one. Companies found through the full SEC search show an initials circle.
'use strict';
const DOMAINS = {
  AAPL: 'apple.com', MSFT: 'microsoft.com', NVDA: 'nvidia.com', AVGO: 'broadcom.com', ORCL: 'oracle.com', CRM: 'salesforce.com',
  ADBE: 'adobe.com', AMD: 'amd.com', INTC: 'intel.com', QCOM: 'qualcomm.com', TXN: 'ti.com', IBM: 'ibm.com',
  CSCO: 'cisco.com', NOW: 'servicenow.com', INTU: 'intuit.com', PLTR: 'palantir.com', SNOW: 'snowflake.com', HUBS: 'hubspot.com',
  TOST: 'toasttab.com', SHOP: 'shopify.com',
  GOOGL: 'google.com', META: 'meta.com', NFLX: 'netflix.com', DIS: 'disney.com', CMCSA: 'comcast.com', T: 'att.com', VZ: 'verizon.com', TMUS: 't-mobile.com',
  JPM: 'jpmorganchase.com', BAC: 'bankofamerica.com', WFC: 'wellsfargo.com', C: 'citigroup.com', GS: 'goldmansachs.com', MS: 'morganstanley.com',
  SCHW: 'schwab.com', USB: 'usbank.com', PNC: 'pnc.com', TFC: 'truist.com', COF: 'capitalone.com', AXP: 'americanexpress.com',
  BLK: 'blackrock.com', V: 'visa.com', MA: 'mastercard.com',
  PGR: 'progressive.com', ALL: 'allstate.com', TRV: 'travelers.com', CB: 'chubb.com', AIG: 'aig.com', MET: 'metlife.com', PRU: 'prudential.com',
  LLY: 'lilly.com', UNH: 'unitedhealthgroup.com', PFE: 'pfizer.com', MRK: 'merck.com', ABBV: 'abbvie.com', BMY: 'bms.com',
  AMGN: 'amgen.com', GILD: 'gilead.com', TMO: 'thermofisher.com', DHR: 'danaher.com', ABT: 'abbott.com', MDT: 'medtronic.com',
  ISRG: 'intuitive.com', CVS: 'cvshealth.com', CI: 'cigna.com', HUM: 'humana.com', ELV: 'elevancehealth.com',
  AMZN: 'amazon.com', WMT: 'walmart.com', COST: 'costco.com', HD: 'homedepot.com', LOW: 'lowes.com', TGT: 'target.com', NKE: 'nike.com',
  MCD: 'mcdonalds.com', SBUX: 'starbucks.com', KO: 'coca-cola.com', PEP: 'pepsico.com', PG: 'pg.com', MO: 'altria.com', PM: 'pmi.com',
  TSLA: 'tesla.com', F: 'ford.com', GM: 'gm.com', UBER: 'uber.com', ABNB: 'airbnb.com', BKNG: 'booking.com', DKNG: 'draftkings.com',
  BA: 'boeing.com', CAT: 'caterpillar.com', DE: 'deere.com', GE: 'geaerospace.com', HON: 'honeywell.com', LMT: 'lockheedmartin.com',
  RTX: 'rtx.com', UPS: 'ups.com', FDX: 'fedex.com', UNP: 'up.com',
  CVX: 'chevron.com', COP: 'conocophillips.com', OXY: 'oxy.com',
  NEE: 'nexteraenergy.com', DUK: 'duke-energy.com', SO: 'southerncompany.com', D: 'dominionenergy.com', AEP: 'aep.com',
  EXC: 'exeloncorp.com', SRE: 'sempra.com', ES: 'eversource.com',
  O: 'realtyincome.com', PLD: 'prologis.com', AMT: 'americantower.com', EQIX: 'equinix.com', SPG: 'simon.com',
  PSA: 'publicstorage.com', WELL: 'welltower.com', VICI: 'viciproperties.com'
};
module.exports = { DOMAINS };
