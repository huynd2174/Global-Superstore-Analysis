let
    Source = SalesData,
    #"Removed Other Columns" = Table.SelectColumns(Source,{"Customer ID", "Customer Name", "Segment"}),
    #"Removed Duplicates" = Table.Distinct(#"Removed Other Columns")
in
    #"Removed Duplicates"
