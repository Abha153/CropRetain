"""
Sourced crop-suitability reference data for the Soil Advisor.

HONESTY RULES FOR THIS FILE
---------------------------
* Every claim below is attached to a source id in SOURCES. Nothing here is
  an unattributed "common knowledge" threshold.
* Published sources DISAGREE with each other (e.g. soybean pH 6.0-7.5 in one
  source, "optimal 5.5-6.5" in another). They are therefore stored as
  separate claims, never merged or averaged into one invented threshold.
* A crop/factor with no cited claim is simply absent. The engine reports it
  as "not assessed", it is never guessed.
* Only the crops listed in CROP_RULES have rules. A crop added to the
  catalogue (app.mock_data.crops) stays UNAVAILABLE until a citable source
  is added here. A factor with no verified claim for a crop (e.g. season for
  Paddy, Tomato and Sugarcane) is reported as "not assessed", never guessed.
* None of these sources is specific to Chhattisgarh. TNAU is Tamil Nadu's
  agricultural university; Vikaspedia, NSDC, NHB and the IARI lecture notes
  are national-level material and FAO is global. See REGIONAL_LIMITATION.
  These rules are a screening aid, not a substitute for a Soil Health Card,
  a soil test or advice from the local KVK / state agriculture department.
* Texture mapping: farmers pick one of TEXTURE_CLASSES. Where a source
  gives a range of textures ("sandy loam to clayey") the classes inside
  that range are listed explicitly; that interpretation is ours and is
  flagged on the claim via `interpreted=True`.

Paddy, Soybean and Chana sources were read on 2026-10-17. The sources added
for Maize, Wheat, Groundnut, Sugarcane, Tomato, Potato and Onion were read on
2026-12-13. URLs may change; re-verify before relying on them. Vikaspedia
pages are rendered client-side, so their wording was checked through search
extracts; confirm in a browser before quoting them.
"""

TEXTURE_CLASSES = [
    "sandy", "sandy_loam", "loam", "silty_clay_loam",
    "clay_loam", "sandy_clay", "clay",
]
SEASONS = ["kharif", "rabi", "zaid"]
IRRIGATION_LEVELS = ["rainfed", "limited", "assured"]

REGIONAL_LIMITATION = (
    "The cited sources are not specific to Chhattisgarh or to any one "
    "district (TNAU is Tamil Nadu's agricultural university; Vikaspedia, "
    "NSDC, NHB and IARI notes are national-level material; FAO is global). "
    "Treat results as a first screening and confirm with a Soil Health "
    "Card, a soil test or your local KVK."
)

SOURCES = {
    "tnau_paddy_oneliner": {
        "title": "Paddy (Oryza sativa) oneliner - Botany & Production Technologies (Dr. Vanangamudi, TNAU)",
        "publisher": "Tamil Nadu Agricultural University (author material, hosted on SlideShare)",
        "url": "https://www.slideshare.net/slideshow/paddy-oneliner-botany-and-production-technologies-pdf/276445545",
        "region_scope": "Tamil Nadu",
    },
    "tnau_paddy_organic": {
        "title": "Organic Farming - Paddy: climate and soil",
        "publisher": "TNAU Agritech Portal",
        "url": "https://agritech.tnau.ac.in/org_farm/orgfarm_prac_agri_paddy_climate.html",
        "region_scope": "Tamil Nadu",
    },
    "tnau_soybean": {
        "title": "Horticulture - Vegetables: Soybean",
        "publisher": "TNAU Agritech Portal",
        "url": "https://agritech.tnau.ac.in/horticulture/horti_vegetables_soybean.html",
        "region_scope": "Tamil Nadu portal; sowing dates stated for northern India",
    },
    "nsdc_soybean": {
        "title": "Soybean Production Technology (preview)",
        "publisher": "NSDC India (Skill Council for Agriculture material)",
        "url": "https://nsdcindia.org/scmp/assets/image/1913597640-20_SoybeanProductionTechnology_preview.pdf",
        "region_scope": "India (national)",
    },
    "vikaspedia_soybean": {
        "title": "A comprehensive guide to soybean cultivation",
        "publisher": "Vikaspedia (package of practices - oilseeds)",
        "url": "https://en.vikaspedia.in/viewcontent/agriculture/crop-production/package-of-practices/oilseeds/a-comprehensive-guide-to-soybean-cultivation?lgn=en",
        "region_scope": "India (national)",
    },
    "vikaspedia_chickpea": {
        "title": "Chick pea (package of practices - pulses)",
        "publisher": "Vikaspedia",
        "url": "https://en.vikaspedia.in/viewcontent/agriculture/crop-production/package-of-practices/pulses/chick-pea?lgn=en",
        "region_scope": "India (national); sowing time stated for North India",
    },
    # ---- added 2026-12-13 -------------------------------------------------
    "iari_maize_niscpr": {
        "title": "Agronomy - Kharif Crops: Maize (Dr. B. Gangaiah, ICAR-IARI)",
        "publisher": "ICAR-IARI lecture notes, hosted in the NISCPR (CSIR) NSDL repository",
        "url": "https://nsdl.niscpr.res.in/bitstream/123456789/525/1/Maize%20-%20Formatted.pdf",
        "region_scope": "India (national)",
    },
    "fao_wheat": {
        "title": "Wheat - crop information (Land & Water)",
        "publisher": "FAO",
        "url": "https://www.fao.org/land-water/databases-and-software/crop-information/wheat/ru/",
        "region_scope": "Global (page text is in English; swap /ru/ for /en/ if the English page loads)",
    },
    "fao_ecocrop_wheat": {
        "title": "EcoCrop data sheet: Triticum aestivum (wheat)",
        "publisher": "FAO EcoCrop",
        "url": "https://ecocrop.apps.fao.org/ecocrop/srv/en/dataSheet?id=2114",
        "region_scope": "Global",
    },
    "vikaspedia_wheat_ipm": {
        "title": "Wheat crop stage-wise IPM",
        "publisher": "Vikaspedia (IPM strategies for wheat)",
        "url": "https://vikaspedia.in/agriculture/crop-production/integrated-pest-managment/ipm-for-cerels/ipm-strategies-for-wheat/wheat-crop-stage-wise-ipm",
        "region_scope": "India (national)",
    },
    "tnau_groundnut_organic": {
        "title": "Organic Farming - Groundnut: climate, season and soil",
        "publisher": "TNAU Agritech Portal (source credited there: Centre for Indian Knowledge Systems, Chennai)",
        "url": "https://agritech.tnau.ac.in/org_farm/orgfarm_prac_agri_groundnut_climate.html",
        "region_scope": "Tamil Nadu portal; season figures describe India",
    },
    "fao_sugarcane": {
        "title": "Sugarcane - crop information (Land & Water)",
        "publisher": "FAO",
        "url": "https://www.fao.org/land-water/databases-software/crop-information/sugarcane/en/",
        "region_scope": "Global",
    },
    "tnau_sugarcane_faq": {
        "title": "Expert System for Sugarcane: frequently asked questions",
        "publisher": "TNAU Agritech Portal",
        "url": "https://agritech.tnau.ac.in/expert_system/sugar/faq.html",
        "region_scope": "Tamil Nadu portal",
    },
    "tnau_tomato_hort": {
        "title": "Horticulture - Vegetables: Tomato",
        "publisher": "TNAU Agritech Portal",
        "url": "https://agritech.tnau.ac.in/horticulture/horti_vegetables_tomato.html",
        "region_scope": "Tamil Nadu",
    },
    "tnau_tomato_organic": {
        "title": "Organic Farming - Tomato: climate, season and soil",
        "publisher": "TNAU Agritech Portal",
        "url": "https://agritech.tnau.ac.in/org_farm/orgfarm_tomato_climate.html",
        "region_scope": "Tamil Nadu portal; seasons described for northern plains and south India",
    },
    "nhb_tomato": {
        "title": "Tomato: soil and climate",
        "publisher": "National Horticulture Board (NHB), India",
        "url": "https://www.nhb.gov.in/pdf/vegetable/tomato/tom012.pdf",
        "region_scope": "India (national)",
    },
    "fao_tomato": {
        "title": "Tomato - crop information (Land & Water)",
        "publisher": "FAO",
        "url": "https://www.fao.org/land-water/databases-and-software/crop-information/tomato",
        "region_scope": "Global",
    },
    "nhb_potato": {
        "title": "Potato: soil and climate",
        "publisher": "National Horticulture Board (NHB), India",
        "url": "https://nhb.gov.in/pdf/vegetable/potato/pot012.pdf",
        "region_scope": "India (national)",
    },
    "tnau_potato_hort": {
        "title": "Horticulture - Vegetables: Potato",
        "publisher": "TNAU Agritech Portal",
        "url": "https://agritech.tnau.ac.in/horticulture/horti_vegetables_potato.html",
        "region_scope": "Tamil Nadu (page describes hill-region cultivation)",
    },
    "vikaspedia_potato": {
        "title": "Potato (package of practices - vegetables)",
        "publisher": "Vikaspedia",
        "url": "https://en.vikaspedia.in/viewcontent/agriculture/crop-production/package-of-practices/vegetables-1/potato",
        "region_scope": "India (national); plateau region and rabi sowing described",
    },
    "nhb_onion": {
        "title": "Onion: soil and climate",
        "publisher": "National Horticulture Board (NHB), India",
        "url": "https://nhb.gov.in/pdf/vegetable/onion/oni012.pdf",
        "region_scope": "India (national)",
    },
    "nhb_onion_season": {
        "title": "Onion: season of planting",
        "publisher": "National Horticulture Board (NHB), India",
        "url": "https://nhb.gov.in/pdf/vegetable/onion/oni011.pdf",
        "region_scope": "India (national); timing differs by state",
    },
    "vikaspedia_onion": {
        "title": "Onion - Allium cepa (package of practices - vegetables)",
        "publisher": "Vikaspedia",
        "url": "https://en.vikaspedia.in/viewcontent/agriculture/crop-production/package-of-practices/vegetables-1/onion-allium-cepa",
        "region_scope": "India (national)",
    },
}

# Catalogue crop name (must match app.mock_data.crops) -> sourced claims.
#   ph:       list of {min, max, source, label}
#   texture:  list of {classes, source, label, interpreted}
#   season:   list of {seasons, source, label}
#   water:    informational notes only -- these produce notes, never a
#             pass/fail check, because mapping a farmer's "rainfed/limited/
#             assured" answer onto millimetres would require an invented
#             conversion.
CROP_RULES = {
    "Paddy (Rice)": {
        "ph": [
            {"min": 5.5, "max": 6.5, "source": "tnau_paddy_oneliner", "label": "optimal"},
            {"min": 5.0, "max": 6.5, "source": "tnau_paddy_organic", "label": "high yield"},
        ],
        "texture": [
            {"classes": ["clay_loam"], "source": "tnau_paddy_oneliner",
             "label": "best soil", "interpreted": False},
            {"classes": ["sandy_clay", "clay"], "source": "tnau_paddy_organic",
             "label": "suitable (alluvial, sandy clay and clayey soils)", "interpreted": False},
        ],
        "season": [],  # no season claim was verified for Chhattisgarh/national use
        "water": [
            {"code": "paddy_high_water", "source": "tnau_paddy_oneliner",
             "applies_to": ["rainfed", "limited"],
             "params": {"low_l": 3000, "high_l": 5000},
             "text": "Paddy needs about 3,000-5,000 litres of water per kg of grain "
                     "(TNAU). Check that rainfall or irrigation can cover this."},
        ],
    },
    "Soybean": {
        "ph": [
            {"min": 6.0, "max": 7.5, "source": "tnau_soybean", "label": "recommended"},
            {"min": 6.0, "max": 7.5, "source": "nsdc_soybean", "label": "most suitable"},
            {"min": 5.5, "max": 6.5, "source": "nsdc_soybean", "label": "optimal"},
        ],
        "texture": [
            {"classes": ["loam"], "source": "tnau_soybean",
             "label": "well-drained fertile loam", "interpreted": False},
            {"classes": ["sandy_loam", "loam", "clay_loam", "silty_clay_loam", "sandy_clay", "clay"],
             "source": "vikaspedia_soybean",
             "label": "sandy loam to clayey soils with medium water-holding capacity",
             "interpreted": True},
        ],
        "season": [
            {"seasons": ["kharif"], "source": "tnau_soybean",
             "label": "sown from the third week of June to first fortnight of July (northern India)"},
        ],
        "water": [
            {"code": "soybean_water_stages", "source": "nsdc_soybean",
             "applies_to": ["rainfed", "limited"],
             "params": {"low_mm": 400, "high_mm": 500},
             "text": "Soybean needs about 400-500 mm of water in a season, most "
                     "critically at germination, flowering and pod filling "
                     "(NSDC). Waterlogging also harms the crop (TNAU)."},
        ],
    },
    "Chana (Gram)": {
        "ph": [
            {"min": 6.0, "max": 8.0, "source": "vikaspedia_chickpea", "label": "best suited"},
        ],
        "texture": [
            {"classes": ["loam", "silty_clay_loam"], "source": "vikaspedia_chickpea",
             "label": "well-drained deep loams or silty clay loams", "interpreted": False},
        ],
        "season": [
            {"seasons": ["rabi"], "source": "vikaspedia_chickpea",
             "label": "winter-season crop"},
        ],
        "water": [
            {"code": "chana_mostly_rainfed", "source": "vikaspedia_chickpea",
             "applies_to": ["rainfed"], "params": {},
             "text": "Chickpea is mostly grown rainfed; where irrigation exists, "
                     "a pre-sowing irrigation is advised (Vikaspedia)."},
        ],
    },
    "Maize": {
        "ph": [
            {"min": 5.5, "max": 7.5, "source": "iari_maize_niscpr", "label": "grown successfully"},
        ],
        "texture": [
            {"classes": ["sandy_loam", "loam"], "source": "iari_maize_niscpr",
             "label": "sandy loam to silty loam are best (silt loam is read as loam)",
             "interpreted": True},
        ],
        "season": [
            {"seasons": ["kharif", "rabi", "zaid"], "source": "iari_maize_niscpr",
             "label": "three crops a year: kharif, rabi and spring (spring read as zaid)"},
        ],
        "water": [
            {"code": "maize_water", "source": "iari_maize_niscpr",
             "applies_to": ["rainfed", "limited"], "params": {"low_mm": 480, "high_mm": 600},
             "text": "Maize needs about 480-600 mm of water over its life cycle and is very "
                     "sensitive to waterlogging (IARI). Rabi and zaid maize is grown under "
                     "irrigation only."},
        ],
    },
    "Wheat": {
        "ph": [
            {"min": 6.0, "max": 8.0, "source": "fao_wheat", "label": "optimum"},
            {"min": 6.0, "max": 7.0, "source": "fao_ecocrop_wheat", "label": "optimal"},
        ],
        "texture": [
            {"classes": ["loam", "clay_loam"], "source": "vikaspedia_wheat_ipm",
             "label": "well-drained loams and clayey loams are considered ideal",
             "interpreted": False},
            {"classes": ["sandy_loam"], "source": "vikaspedia_wheat_ipm",
             "label": "good crops have also been raised on sandy loams",
             "interpreted": False},
        ],
        "season": [
            {"seasons": ["rabi"], "source": "vikaspedia_wheat_ipm",
             "label": "rabi (winter) crop, sown October to December"},
        ],
        "water": [
            {"code": "wheat_water", "source": "fao_wheat",
             "applies_to": ["rainfed", "limited"], "params": {"low_mm": 450, "high_mm": 650},
             "text": "Wheat needs about 450-650 mm of water for high yields, depending on "
                     "climate and crop duration (FAO)."},
        ],
    },
    "Groundnut": {
        "ph": [
            {"min": 6.0, "max": 6.5, "source": "tnau_groundnut_organic",
             "label": "good yields are possible"},
        ],
        "texture": [
            {"classes": ["sandy_loam"], "source": "tnau_groundnut_organic",
             "label": "well-drained, light, friable sandy loam is ideal", "interpreted": False},
        ],
        "season": [
            {"seasons": ["kharif", "rabi"], "source": "tnau_groundnut_organic",
             "label": "about 85% is sown in kharif; about 10% is raised in rabi (October-March)"},
        ],
        "water": [],
    },
    "Sugarcane": {
        "ph": [
            {"min": 5.0, "max": 8.5, "source": "fao_sugarcane",
             "label": "grows in this range; optimum is about 6.5"},
        ],
        "texture": [
            {"classes": ["sandy_loam", "loam", "silty_clay_loam", "clay_loam"],
             "source": "tnau_sugarcane_faq",
             "label": "can be grown in all soils from sandy loam to clay loam",
             "interpreted": True},
        ],
        "season": [],  # planting windows (autumn / spring / adsali) are not mapped onto
                       # kharif/rabi/zaid: that mapping would be an invented conversion
        "water": [
            {"code": "sugarcane_water", "source": "fao_sugarcane",
             "applies_to": ["rainfed", "limited"], "params": {"low_mm": 1500, "high_mm": 2500},
             "text": "Sugarcane needs about 1,500-2,500 mm of water spread evenly over the "
                     "growing season (FAO). Check that rainfall or irrigation can cover this."},
        ],
    },
    "Tomato": {
        "ph": [
            {"min": 6.5, "max": 7.5, "source": "tnau_tomato_hort", "label": "recommended"},
            {"min": 6.0, "max": 8.5, "source": "tnau_tomato_organic", "label": "ideal"},
            {"min": 6.0, "max": 7.0, "source": "nhb_tomato", "label": "ideal"},
        ],
        "texture": [
            {"classes": ["sandy_loam", "loam", "clay_loam"], "source": "tnau_tomato_hort",
             "label": "well-drained loamy soils rich in organic matter",
             "interpreted": True},
            {"classes": ["sandy_loam"], "source": "tnau_tomato_organic",
             "label": "sandy loam rich in organic matter is best suited", "interpreted": False},
            {"classes": ["sandy_loam"], "source": "nhb_tomato",
             "label": "well-drained sandy or red loam soils are ideal", "interpreted": True},
        ],
        "season": [],  # tomato can be grown nearly all year; no season rule is cited
        "water": [
            {"code": "tomato_water", "source": "fao_tomato",
             "applies_to": ["rainfed", "limited"], "params": {"low_mm": 400, "high_mm": 600},
             "text": "A tomato crop of 90-120 days needs about 400-600 mm of water, and "
                     "waterlogging raises disease risk (FAO)."},
        ],
    },
    "Potato": {
        "ph": [
            {"min": 5.2, "max": 6.4, "source": "nhb_potato", "label": "ideal"},
            {"min": 4.8, "max": 5.4, "source": "tnau_potato_hort",
             "label": "optimum (page describes hill-region cultivation)"},
        ],
        "texture": [
            {"classes": ["loam", "sandy_loam"], "source": "nhb_potato",
             "label": "loamy and sandy loam soils rich in organic matter are most suitable",
             "interpreted": False},
        ],
        "season": [
            {"seasons": ["kharif", "rabi"], "source": "vikaspedia_potato",
             "label": "plateau region takes kharif and rabi crops; rabi is sown from mid-October to November"},
        ],
        "water": [],
    },
    "Onion": {
        "ph": [
            {"min": 5.8, "max": 6.5, "source": "nhb_onion", "label": "optimum"},
            {"min": 6.0, "max": 7.5, "source": "vikaspedia_onion", "label": "optimum pH range"},
        ],
        "texture": [
            {"classes": ["sandy_loam", "loam", "silty_clay_loam", "clay_loam", "sandy_clay", "clay"],
             "source": "nhb_onion",
             "label": "deep friable sandy loam to clay soil rich in humus is ideal",
             "interpreted": True},
        ],
        "season": [
            {"seasons": ["kharif", "rabi"], "source": "nhb_onion_season",
             "label": "sown and transplanted in kharif and rabi (timing differs by state)"},
        ],
        "water": [],
    },
}
