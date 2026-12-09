# The invented village's folds, in the core's neutral calls.
from verso.core.folds.calls import different, mention, person

person("foma_lukich",
       mention("r1:Тихие Ключи/7-1-12/1850/note/13/who", "фома_лукич"),
       mention("r1:Тихие Ключи/7-1-12/1851/note/5/who", "фома_лукич"),
       )

person("agafja",
       mention("r1:Тихие Ключи/7-1-12/1850/note/12/who", "агафья_пахомовна"),
       mention("r1:Тихие Ключи/7-1-12/1851/note/6/who", "агафья_пахомовна"),
       )

different(mention("r1:Тихие Ключи/7-1-12/1850/note/11/who", "фома_лукич"), "foma_lukich")
