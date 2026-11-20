from st3215 import ST3215

servo = ST3215('/dev/ttyUSB0')
ids = servo.ListServos()

def getTemp( ID= None ) :
    ids = [ID] if id is not None else ids
    Temp = []
    for i in ids :
        Val = servo.ReadTemperature(i)
        Temp.append[Val]

    return Temp

def getLoad(ID= None) :
    ids = [ID] if id is not None else ids
    Torque = []
    for i in ids :
        Val = servo.ReadLoad(i)
        Torque.append[Val]

    return Torque

def getAccel(ID= None) :
    ids = [ID] if id is not None else ids
    Accel = []
    for i in ids :
        Val = servo.ReadAccelaration(i)
        Accel.append[Val]

    return Accel