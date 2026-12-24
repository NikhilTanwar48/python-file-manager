# create a python backend for RUD perations where user has the options to do them 
# CRUD is create,Read,Update,Delete

import os
from pathlib import Path

def createfile():
    try:
        name=input("enter the name you want for the file: \n")
        path=Path(name)
        if not path.exists():
            with open(name,"w") as fs:
                data=input("what do u want to write in the file: \n")
                fs.write(data)
            print("file created and content added to it successfully. \n")
        else:
            print("File name already exists. \n")
    except Exception as err:
        print(f"the file has following error: \n {err}")


def readfile():
    try:
        name=input("enter the name of the file you want to read: \n")
        path=Path(name)
        if path.exists():
            with open(name,"r") as fs:
                content=fs.read()
                print(content)
            print("file read successfully.\n above is the the file content.\n")
        else:
            print("file does not exist.\n")
    except Exception as err:
        print(f"error occured while reading.\n {err}")

def updatefile():
    try:
        name=input("name of the file you want to update.\n")
        path=Path(name)
        if path.exists():
            print("Operations:")
            print("1. update name of file.\n")
            print("2. append file.\n")
            print("3. overwrite file.\n")

            slct=int(input("enter the number of operation u want to do.\n"))

            if slct==1:
                newname=input("enter the new name of the file.\n")
                new_path=Path(newname)
                if not new_path.exists():
                    path.rename(new_path)
                    print("renamed.\n")
                else:
                    print("File name already exist please choose another and try again.\n")
            elif slct==2:
                with open(path,"a") as fs:
                    data=input("what would u like to append to the document please enter.\n")
                    fs.write(data)
                print("Document appended successfully.\n")
            elif slct==3:
                with open(path,"w") as fs:
                    data=input("what would u like to overwrite the file with. \n")
                    fs.write(data)
                print("document overwritten successfully.\n")
    except Exception as err:
        print(f"an error occured while overwritting file. \n {err}")

def deletefile():
    try:
        name=input("enter the name of the file you want to delete.\n")
        path=Path(name)
        if path.exists():
            path.unlink()
            print("file deleted successfully.")
    except Exception as err:
        print(f"an error occured while deletion.\n {err}")
    
print("1. Select if you want to Create a new file.\n")
print("2. Select if you want to Read a file.\n")
print("3. Select if you want to Update a file.\n")
print("4. Select if you want to Delete a file.\n")

num=int(input("Enter the number choice you want to do:- \n"))
if num ==1:
    createfile()
elif num ==2:
    readfile()
elif num==3:
    updatefile()
elif num==4:
    deletefile()
