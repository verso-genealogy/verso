# geni_profile._1849_01_20_savva_kuzmich_chernilkin_mk_marriages_3_witness_1 Савва Кузьмич Чернилкин
resource "geni_profile" "_1849_01_20_savva_kuzmich_chernilkin_mk_marriages_3_witness_1" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Savva"
      middle_name = "Kuz'mich"
      last_name   = "Chernilkin"
    }
    "ru" = {
      first_name  = "Савва"
      middle_name = "Кузьмич"
      last_name   = "Чернилкин"
    }
  }
  birth = {
    date = {
      range     = "between"
      circa     = true
      year      = 1789
      end_circa = true
      end_year  = 1832
    }
  }
  death = {
    date = {
      range = "after"
      day   = 20
      month = 1
      year  = 1849
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>МК Заманиловка 1849:</strong> поручитель на свадьбе
        Комментарий из МК:
        >Имена в МК: Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ
        EOT
    )
  }
}

resource "geni_document" "marriage_of_foma_lukich_brjukvin_and_agafija_petrovna_m3_1849" {
  title       = "Метрическая книга Заманиловка 1849: брак Фома Лукич Брюквин и Агафия Петровна"
  description = <<-EOT
        Метрическая книга Заманиловка 1849: брак Фома Лукич Брюквин и Агафия Петровна
        Архив: ГА Глуповской области
        Фонд: 12
        Опись: 3
        Дело: 45
        Лист:
        № записи: 3
    EOT
  text        = <<-EOT
        Метрическая книга 1849: брак Фома Лукич Брюквин и Агафия Петровна
        Архив: ГА Глуповской области
        Фонд: 12
        Опись: 3
        Дело: 45
        Лист:
        № записи: 3

        Дата венчания: 20.1.1849
        Жених: Фома Лукич Брюквин 22
        Невеста: Агафия Петровна 19
        Свидетель 1: Савва Кузьмич Чернилкин

        Комментарий: Имена в МК: Фома Лукинъ Брюквинъ; Агафья Петрова; Савва Кузьминъ Чернилкинъ
    EOT
  date = {
    day   = 20
    month = 1
    year  = 1849
  }
  labels = [
    "Marriage",
  ]
  location = {
    city    = "село Заманиловка"
    county  = "Ротозейский уезд"
    state   = "Глуповская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile.foma_lukich_brjukvin.id,
    geni_profile.agafija_petrovna_brjukvina.id,
    geni_profile._1849_01_20_savva_kuzmich_chernilkin_mk_marriages_3_witness_1.id,
  ]
}

