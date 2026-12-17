let
    Source = SalesData,
    #"Removed Other Columns" = Table.SelectColumns(Source,{"Product ID", "Category", "Sub-Category", "Product Name"}),
    #"Removed Duplicates" = Table.Distinct(#"Removed Other Columns", {"Product ID"}),
    #"Merged Queries" = Table.NestedJoin(#"Removed Duplicates", {"Product ID"}, #"SalesData (2)", {"Product ID"}, "SalesData (2)", JoinKind.LeftOuter),
    #"Expanded SalesData (2)" = Table.ExpandTableColumn(#"Merged Queries", "SalesData (2)", {"AverageSellingPrice"}, {"SalesData (2).AverageSellingPrice"}),
    #"Renamed Columns" = Table.RenameColumns(#"Expanded SalesData (2)",{{"SalesData (2).AverageSellingPrice", "AverageSellingPrice"}}),
    #"Sorted Rows" = Table.Sort(#"Renamed Columns",{{"AverageSellingPrice", Order.Descending}}),
    #"Added Conditional Column" = Table.AddColumn(#"Sorted Rows", "Product Price Tier", each if [AverageSellingPrice] <= 50 then "Low" else if [AverageSellingPrice] <= 200 then "Medium" else if [AverageSellingPrice] > 200 then "High" else "Undefined"),
    #"Added Custom" = Table.AddColumn(#"Added Conditional Column", "Brand", each let
    Base = if Text.Contains([Product Name], ",") then Text.Trim(Text.BeforeDelimiter([Product Name], ",")) else Text.Trim([Product Name]),
    Brands = {"Samsung", "Nokia", "Motorola", "Novimex", "Sharp", "Cisco", "Brother", "Harbour Creations", "Apple", "Sauder", "Bevis", "Chromcraft", "Hon", "KitchenAid", "Office Star", "Breville", "SAFCO", "Ikea", "Konica", "Panasonic", "Canon", "Hewlett"}
in
    if List.AnyTrue(List.Transform(Brands, each Text.StartsWith(Base, _))) then List.First(List.Select(Brands, each Text.StartsWith(Base, _))) else Text.BeforeDelimiter(Base, " ")),
    #"Added Custom1" = Table.AddColumn(#"Added Custom", "Color", each let
    Attr = if Text.Contains([Product Name], ",") then Text.Trim(Text.AfterDelimiter([Product Name], ",")) else "",
    Colors = {"Black", "White", "Red", "Blue", "Gray", "Silver", "Indigo", "Ebony", "Sky Alder", "Space Gray", "Multicolor"}
in
    if Attr = "" then null else if List.Contains(Colors, Attr) then Attr else if Text.Contains(Attr, ",") and List.Contains(Colors, Text.Trim(Text.AfterDelimiter(Attr, ","))) then Text.Trim(Text.AfterDelimiter(Attr, ",")) else null),
    #"Added Custom2" = Table.AddColumn(#"Added Custom1", "Custom", each if List.Contains({"Samsung", "Nokia", "Motorola", "Novimex", "Sharp", "Cisco", "Brother", "Harbour Creations", "Apple", "Sauder", "Bevis", "Chromcraft", "Hon", "KitchenAid", "Office Star", "Breville", "SAFCO", "Ikea", "Konica", "Panasonic", "Canon", "Hewlett"}, [Brand]) then [Brand] else null),
    #"Removed Columns" = Table.RemoveColumns(#"Added Custom2",{"Brand"}),
    #"Renamed Columns1" = Table.RenameColumns(#"Removed Columns",{{"Custom", "Brand"}, {"Sub-Category", "ProductLines"}})
in
    #"Renamed Columns1"
