from robyn import Robyn
app = Robyn(__file__)
@app.get( "/" )
async  def  home ( request ):
    return  "Bonjour de Robyn"
 app.start(port= 8080 )
