from datetime import date,timedelta
import unittest
from clipmini_qt.review_zodiac import read_zodiac,SIGN_NAMES

class Zodiac(unittest.TestCase):
    def test_calendar_boundaries_and_leap_day(self):
        checks={"2027-01-19":"摩羯座","2027-01-20":"水瓶座","2027-02-18":"水瓶座","2027-02-19":"双鱼座",
                "2028-02-29":"双鱼座","2027-03-20":"双鱼座","2027-03-21":"白羊座","2027-04-19":"白羊座","2027-04-20":"金牛座",
                "2027-05-21":"双子座","2027-06-21":"巨蟹座","2027-07-23":"狮子座","2027-08-23":"处女座","2027-09-23":"天秤座",
                "2027-10-23":"天蝎座","2027-11-22":"射手座","2027-12-22":"摩羯座"}
        for day,sign in checks.items():self.assertEqual(read_zodiac(day)["season"],sign)
    def test_all_choices_reproducible_and_not_birth_data(self):
        d="2027-02-06"
        for sign in SIGN_NAMES:
            r=read_zodiac(d,sign)
            self.assertEqual(r,read_zodiac(d,sign))
            self.assertEqual(r["sign"],sign);self.assertEqual(r["season"],"水瓶座")
            self.assertIn("仅供娱乐",r["disclaimer"]);self.assertTrue(r["prompt"] and r["text"])
        self.assertEqual(read_zodiac(d,"invalid")["sign"],"水瓶座")
        self.assertEqual(len(read_zodiac(d)["choices"]),13)
        results={read_zodiac(date(2027,2,1)+timedelta(days=i),"狮子座")["text"] for i in range(30)}
        self.assertGreater(len(results),1)
if __name__=="__main__":unittest.main()
