from verso.core.targets.geni import GeniDate, GeniEvent, GeniProfile, GeniUnion
from verso.core import places

locations = places.current().bodies  # the corpus's places

# An invented consolidation config in today's form: the old side of the folds' adapter and codemod tests.
profile_move_list = {}
profiles_to_consolidate = {
    # Фома: жених 1849 года и отец 1850-го.
    "foma_lukich_brjukvin": {
        "generate_moved_block": True,
        "profile_names": [
            "_1849_01_20_foma_lukich_brjukvin_mk_marriages_3_groom",
            "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
        ],
        "keeper": "_1850_03_04_foma_lukich_brjukvin_mk_births_7_father",
        "preference": GeniProfile(last_name="Брюквин", nicknames=["Брюквинъ"]),
        "ignore": [GeniProfile(middle_name="Игнатьевич")],
        # Проект держит Geni.
        "additional_info": [
            GeniProfile(projects=["data.geni_project.zamanilovka.id"]),
            GeniProfile(death=GeniEvent(date=GeniDate(year=1890, date_range="after"))),
        ],
        "override": GeniProfile(current_residence=locations["Заманиловка"], about="Из записок семьи."),
    },
    "agafija_petrovna_brjukvina": {
        "profile_names": [
            "_1849_01_20_agafija_petrovna_brjukvina_mk_marriages_3_bride",
            "_1850_03_04_agafija_petrovna_brjukvina_mk_births_7_mother",
        ],
        "additional_info": [GeniProfile(last_name="Брюквина", birth_last_name="Чернилкина")],
    },
    # Отец Нила и Фомы, в сказке не записан.
    "ignatij_brjukvin": {
        "profile_names": [
            "_1850_00_00_unknown_rs_4_not_recorded_head_of_family",
        ],
        "additional_info": [GeniProfile(first_name="Игнатий")],
    },
}

for union_new_name, union_data in profiles_to_consolidate.items():
    _names = union_data["profile_names"]
    assert isinstance(_names, list)  # heterogeneous entry dict; profile_names is always a list
    for union_name in _names:
        profile_move_list[union_name] = union_new_name

unions_to_consolidate = {
    "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina": {
        "union_names": [
            "foma_lukich_brjukvin_and_agafija_petrovna_m3_1849",
            "foma_lukich_brjukvin_and_agafija_petrovna_brjukvina_7_1850",
        ],
        "override": GeniUnion(marriage=GeniEvent(date=GeniDate(day=20, month=1, year=1849),
                                                 location=locations["Заманиловка"])),
    },
}

union_move_list_v2 = {}

for union_new_name, union_data in unions_to_consolidate.items():
    _union_names = union_data.get("union_names", [])
    assert isinstance(_union_names, list)  # heterogeneous entry dict; union_names is always a list
    for union_name in _union_names:
        union_move_list_v2[union_name] = union_new_name
