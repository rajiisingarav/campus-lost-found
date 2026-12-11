INSERT INTO items(user_id,kind,title,category,location,event_date,description,contact,status) VALUES
(2,'lost','Black scientific calculator','Electronics','Maths block, room 204','2026-12-07','Casio, initials AK on the back.','asha@campus.edu','open'),
(3,'found','Blue water bottle','Other','Library reading hall','2026-12-08','Steel bottle with stickers.','ravi@campus.edu','open'),
(3,'found','Bunch of three keys','Keys','Parking area B','2026-12-09','Red keychain.','ravi@campus.edu','open'),
(2,'lost','Student ID card','ID & Cards','Canteen','2026-12-10','Second-year CSE card.','asha@campus.edu','open'),
(2,'found','Grey backpack','Bags','Auditorium','2026-12-03','Notebooks inside.','asha@campus.edu','returned');
INSERT INTO claims(item_id,user_id,message) VALUES(2,2,'My bottle has a dent near the base and a green sticker.');
