from st3215 import ST3215

servo = ST3215('/dev/ttyUSB0')
ids = servo.ListServos()

def getTemp() :
    Temp = []
    for i in ids :
        Val = servo.ReadTemperature(i)
        Temp.append[Val]

    return Temp

def getLoad() :
    Torque = []
    for i in ids :
        Val = servo.ReadLoad(i)
        Torque.append[Val]

    return Torque

def getAccel() :
    Accel = []
    for i in ids :
        Val = servo.ReadAccelaration(i)
        Accel.append[Val]

    return Accel