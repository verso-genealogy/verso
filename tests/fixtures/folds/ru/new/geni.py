from verso.core.targets.geni import GeniDate, GeniEvent, GeniProfile, GeniUnion
from verso.core.targets.geni.layer import KNOWN, geni, geni_union, location

geni("foma_lukich_brjukvin",
     legacy=["_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom",
             "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father"],
     keeper="_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
     moved=True,
     # Проект держит Geni.
     additional_info=[GeniProfile(projects=["data.geni_project.zamanilovka.id"]), KNOWN],
     override=GeniProfile(about="Из записок семьи."))

geni("agafija_petrovna_brjukvina",
     legacy=["_1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride",
             "_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother"])

geni("ignatij_brjukvin", legacy=["_1850_00_00_unknown_rs_4_not_recorded_head_of_family"])

geni_union("foma_lukich_brjukvin_and_agafija_petrovna_brjukvina",
           union_names=["foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",
                        "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850"],
           override=GeniUnion(marriage=GeniEvent(date=GeniDate(day=20, month=1, year=1849),
                                                 location=location("Заманиловка"))))
