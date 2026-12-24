"""Column definitions shared by every stage."""
TEXT_COLUMNS = ["OriginalCurrency", "Neighborhood", "City", "PropertyType",
                "PropertyCondition", "Standing", "DeliveryDate"]
NUMERIC_COLUMNS = ["SalePrice", "LotArea", "TotRmsAbvGrd", "Bedroom", "FullBath",
                   "FloorNumber", "lat", "lon"]
FLAG_COLUMNS = [
    "IsGroundFloor", "IsHighStanding", "IsOffPlan", "IsDuplex", "IsPenthouse", "IsStudio",
    "IsNew", "MentionsSeaView", "MentionsParking", "MentionsLuxury", "MentionsNewConstruct",
    "MentionsInvestment", "MentionsCloseToSea", "HasGarage", "HasTerrace", "HasElevator",
    "CentralAir", "CentralHeating", "HasSecurity", "EquippedKitchen", "DoubleGlazing",
    "HasBalcony", "HasPool", "HasGarden", "IsFurnished", "SeaView", "HasReinforcedDoor",
    "HasStorageRoom", "HasEuropeanLounge",
]
META_COLUMNS = ["url", "scraped_at"]
COLUMNS = TEXT_COLUMNS + NUMERIC_COLUMNS + FLAG_COLUMNS + META_COLUMNS
FINGERPRINT = ["SalePrice", "LotArea", "Bedroom", "City", "Neighborhood"]
