from st3215 import ST3215

servo = ST3215('/dev/ttyACM0')
ids = servo.ListServos()



def getTemp( ID= None ) :
    target_ids = [ID] if ID is not None else ids
    Temp = [] 
    for i in target_ids :
        Val = servo.ReadTemperature(i)
        Temp.append(Val)
    return Temp

def getLoad(ID= None) :
    target_ids = [ID] if ID is not None else ids
    Torque = []
    for i in target_ids :
        Val = servo.ReadLoad(i)
        Torque.append(Val)

    return Torque

def getAccel(ID= None) :
    target_ids = [ID] if ID is not None else ids
    Accel = []
    for i in target_ids :
        Val = servo.ReadAccelaration(i)
        Accel.append(Val)

    return Accel

def getCurrent(ID= None) :
    target_ids = [ID] if ID is not None else ids
    current = []
    for i in target_ids :
        Val = servo.ReadCurrent(i)
        current.append(Val)

    return current
