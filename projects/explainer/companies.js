// Popular companies for the explainer's search box and sector browser. Every one of these
// was run through the explainer in the wide test (sweep.js), so each gives a full read.
// Names are how people search for them; the ticker is what the explainer looks up.
window.FX_SECTORS = [
  { key: 'tech', name: 'Technology', companies: [
    ['AAPL', 'Apple'], ['MSFT', 'Microsoft'], ['NVDA', 'Nvidia'], ['AVGO', 'Broadcom'], ['ORCL', 'Oracle'], ['CRM', 'Salesforce'],
    ['ADBE', 'Adobe'], ['AMD', 'AMD (Advanced Micro Devices)'], ['INTC', 'Intel'], ['QCOM', 'Qualcomm'], ['TXN', 'Texas Instruments'], ['IBM', 'IBM'],
    ['CSCO', 'Cisco'], ['NOW', 'ServiceNow'], ['INTU', 'Intuit'], ['PLTR', 'Palantir'], ['SNOW', 'Snowflake'], ['HUBS', 'HubSpot'], ['TOST', 'Toast'], ['SHOP', 'Shopify']] },
  { key: 'media', name: 'Media and telecom', companies: [
    ['GOOGL', 'Alphabet (Google)'], ['META', 'Meta (Facebook)'], ['NFLX', 'Netflix'], ['DIS', 'Disney'], ['CMCSA', 'Comcast'],
    ['T', 'AT&T'], ['VZ', 'Verizon'], ['TMUS', 'T-Mobile US']] },
  { key: 'fin', name: 'Financial services', companies: [
    ['JPM', 'JPMorgan Chase'], ['BAC', 'Bank of America'], ['WFC', 'Wells Fargo'], ['C', 'Citigroup'], ['GS', 'Goldman Sachs'], ['MS', 'Morgan Stanley'],
    ['SCHW', 'Charles Schwab'], ['USB', 'U.S. Bancorp'], ['PNC', 'PNC Financial'], ['TFC', 'Truist'], ['COF', 'Capital One'], ['AXP', 'American Express'],
    ['BLK', 'BlackRock'], ['V', 'Visa'], ['MA', 'Mastercard']] },
  { key: 'ins', name: 'Insurance', companies: [
    ['PGR', 'Progressive'], ['ALL', 'Allstate'], ['TRV', 'Travelers'], ['CB', 'Chubb'], ['AIG', 'AIG'], ['MET', 'MetLife'], ['PRU', 'Prudential Financial']] },
  { key: 'health', name: 'Healthcare', companies: [
    ['LLY', 'Eli Lilly'], ['UNH', 'UnitedHealth'], ['PFE', 'Pfizer'], ['MRK', 'Merck'], ['ABBV', 'AbbVie'], ['BMY', 'Bristol Myers Squibb'],
    ['AMGN', 'Amgen'], ['GILD', 'Gilead'], ['TMO', 'Thermo Fisher'], ['DHR', 'Danaher'], ['ABT', 'Abbott'], ['MDT', 'Medtronic'],
    ['ISRG', 'Intuitive Surgical'], ['CVS', 'CVS Health'], ['CI', 'Cigna'], ['HUM', 'Humana'], ['ELV', 'Elevance Health']] },
  { key: 'retail', name: 'Retail', companies: [
    ['AMZN', 'Amazon'], ['WMT', 'Walmart'], ['COST', 'Costco'], ['HD', 'Home Depot'], ['LOW', "Lowe's"], ['TGT', 'Target'], ['NKE', 'Nike']] },
  { key: 'food', name: 'Food, drink and household', companies: [
    ['MCD', "McDonald's"], ['SBUX', 'Starbucks'], ['KO', 'Coca-Cola'], ['PEP', 'PepsiCo'], ['PG', 'Procter & Gamble'], ['MO', 'Altria'], ['PM', 'Philip Morris']] },
  { key: 'travel', name: 'Cars, travel and leisure', companies: [
    ['TSLA', 'Tesla'], ['F', 'Ford'], ['GM', 'General Motors'], ['UBER', 'Uber'], ['ABNB', 'Airbnb'], ['BKNG', 'Booking Holdings'], ['DKNG', 'DraftKings']] },
  { key: 'ind', name: 'Industrials', companies: [
    ['BA', 'Boeing'], ['CAT', 'Caterpillar'], ['DE', 'Deere'], ['GE', 'GE Aerospace'], ['HON', 'Honeywell'], ['LMT', 'Lockheed Martin'],
    ['RTX', 'RTX (Raytheon)'], ['UPS', 'UPS'], ['FDX', 'FedEx'], ['UNP', 'Union Pacific']] },
  { key: 'energy', name: 'Energy', companies: [
    ['CVX', 'Chevron'], ['COP', 'ConocoPhillips'], ['OXY', 'Occidental Petroleum']] },
  { key: 'util', name: 'Utilities', companies: [
    ['NEE', 'NextEra Energy'], ['DUK', 'Duke Energy'], ['SO', 'Southern Company'], ['D', 'Dominion Energy'], ['AEP', 'American Electric Power'],
    ['EXC', 'Exelon'], ['SRE', 'Sempra'], ['ES', 'Eversource']] },
  { key: 'reit', name: 'Real estate (REITs)', companies: [
    ['O', 'Realty Income'], ['PLD', 'Prologis'], ['AMT', 'American Tower'], ['EQIX', 'Equinix'], ['SPG', 'Simon Property'],
    ['PSA', 'Public Storage'], ['WELL', 'Welltower'], ['VICI', 'VICI Properties']] }
];
window.FX_POPULAR = ['AAPL', 'NVDA', 'MSFT', 'AMZN', 'JPM', 'KO', 'MCD', 'ES'];
