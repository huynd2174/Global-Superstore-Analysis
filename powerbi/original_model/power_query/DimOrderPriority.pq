let
    Source = SalesData,
    #"Removed Other Columns" = Table.SelectColumns(Source,{"Order Priority"}),
    #"Removed Duplicates" = Table.Distinct(#"Removed Other Columns"),
    #"Added Index" = Table.AddIndexColumn(#"Removed Duplicates", "Index", 1, 1, Int64.Type),
    #"Renamed Columns" = Table.RenameColumns(#"Added Index",{{"Index", "OrderPriorityKey"}})
in
    #"Renamed Columns"
