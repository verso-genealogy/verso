# geni_profile._1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member Нил Игнатьевич Брюквин
resource "geni_profile" "_1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Nil"
      middle_name = "Ignat'evich"
      last_name   = "Brjukvin"
    }
    "ru" = {
      first_name  = "Нил"
      middle_name = "Игнатьевич"
      last_name   = "Брюквин"
    }
  }
  current_residence = {
    city    = "село Заманиловка"
    county  = "Ротозейский уезд"
    state   = "Глуповская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1810
    }
  }
  death = {
    date = {
      range = "after"
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>РС Заманиловка 1850:</strong> семья 4
        Возраст: 40 лет
        Роль в семье: глава
        Комментарий из РС 1850 года:
        >ФИО в документе: Нилъ Игнатьевъ Брюквинъ
        EOT
    )
  }
}

# geni_profile._1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member Фома Игнатьевич Брюквин
resource "geni_profile" "_1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member" {
  gender = "male"
  alive  = false
  public = true
  names = {
    "en-US" = {
      first_name  = "Foma"
      middle_name = "Ignat'evich"
      last_name   = "Brjukvin"
    }
    "ru" = {
      first_name  = "Фома"
      middle_name = "Игнатьевич"
      last_name   = "Брюквин"
    }
  }
  current_residence = {
    city    = "село Заманиловка"
    county  = "Ротозейский уезд"
    state   = "Глуповская губерния"
    country = "Россия"
  }
  birth = {
    date = {
      circa = true
      year  = 1820
    }
  }
  death = {
    date = {
      range = "after"
      year  = 1850
    }
  }
  about = {
    "ru" = trimspace(<<-EOT
        <strong>РС Заманиловка 1850:</strong> семья 4
        Возраст: 30 лет
        Роль в семье: брат Нила Игнатьевича
        Комментарий из РС 1850 года:
        >ФИО в документе: Фома Игнатьевъ Брюквинъ
        EOT
    )
  }
}

resource "geni_document" "census_of_the_family_number_4_1850" {
  title       = "Ревизская сказка Заманиловка 1850: семья 4"
  description = <<-EOT
                    Ревизская сказка Заманиловка 1850: семья 4
                    Архив: ГА Глуповской области
                    Фонд: 12
                    Опись: 3
                    Дело: 47
                    Лист: 5об-6
                    № семьи / № Двора: 4
                EOT
  text        = <<-EOT
                    Ревизская сказка Заманиловка 1850: семья 4
                    Архив: ГА Глуповской области
                    Фонд: 12
                    Опись: 3
                    Дело: 47
                    Лист: 5об-6
                    № семьи / № Двора: 4


                    ---
                    №. Роль   Имя                    Возраст в пред./текущей ревизии

                    ---
                    1. глава: Нил Игнатьевич Брюквин: -/40
                    Комментарий: ФИО в документе: Нилъ Игнатьевъ Брюквинъ

                    ---
                    2. брат (1): Фома Игнатьевич Брюквин: -/30
                    Комментарий: ФИО в документе: Фома Игнатьевъ Брюквинъ
                EOT
  date = {
    year = 1850
  }
  labels = [
    "Census",
  ]
  location = {
    city    = "село Заманиловка"
    county  = "Ротозейский уезд"
    state   = "Глуповская губерния"
    country = "Россия"
  }
  profiles = [
    geni_profile._1850_00_00_nil_ignatevich_brjukvin_rs_4_1_family_member.id,
    geni_profile._1850_00_00_foma_ignatevich_brjukvin_rs_4_2_family_member.id,
  ]
}

